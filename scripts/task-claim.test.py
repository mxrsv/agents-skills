#!/usr/bin/env python3
"""Offline tests of task-claim: a fake Linear, a fake T3 database and fake GitHub facts. No network, writes nothing outside a temp dir."""
import contextlib, datetime, importlib.machinery, importlib.util, io, json, os, sqlite3, sys, tempfile, unittest

sys.dont_write_bytecode = True
LOADER = importlib.machinery.SourceFileLoader("task_claim", os.path.join(os.path.dirname(os.path.abspath(__file__)), "task-claim"))
tc = importlib.util.module_from_spec(importlib.util.spec_from_loader("task_claim", LOADER))
LOADER.exec_module(tc)
STATES = [{"id": t, "name": n, "type": t} for t, n in (("backlog", "Backlog"), ("started", "Doing"), ("completed", "Done"))]
PR = "https://github.com/o/r/pull/%d"
EVIDENCE = ["--did", "sửa tên bị lặp", "--ran", "scripts/test.sh", "--result", "290 test pass", "--left", "không có"]


def stamp(minutes=0):
    return (datetime.datetime.utcnow() - datetime.timedelta(minutes=minutes)).strftime("%Y-%m-%dT%H:%M:%S.000Z")


class Case(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        tc.T3_DATA, tc.READ_ONLY = self.dir.name, False
        self.server(True)
        db = self.db()
        db.executescript("""create table orchestration_v2_projection_threads(thread_id,updated_at,archived_at,deleted_at,payload_json);
          create table orchestration_v2_projection_runs(thread_id,ordinal,status,requested_at,completed_at);
          create table orchestration_v2_projection_runtime_requests(thread_id,status);
          create table orchestration_v2_projection_turn_items(thread_id,type,status);""")
        db.commit()
        self.state, self.comments, self.writes, self.fail_on = "backlog", [], 0, None
        self.prs, self.search = {}, ([], None)
        tc.gql, tc.gh, tc.pr_facts = self.gql, self.gh, self.facts
        self.thread("live", ("running", 5, None))
        self.thread("dead", ("completed", 200, 180))

    def db(self):
        return sqlite3.connect(self.dir.name + "/statev2.sqlite")

    def sql(self, text, *params):
        with contextlib.closing(self.db()) as db:
            db.execute(text, params)
            db.commit()

    def server(self, up):
        with open(self.dir.name + "/server-runtime.json", "w") as f:
            json.dump({"pid": os.getpid() if up else 2 ** 22 + 1}, f)

    def thread(self, name, *runs, updated=1, payload=None):
        self.sql("insert into orchestration_v2_projection_threads values(?,?,null,null,?)", name, stamp(updated), json.dumps(payload or {}))
        for i, (status, asked, ended) in enumerate(runs):
            self.sql("insert into orchestration_v2_projection_runs values(?,?,?,?,?)", name, i, status, stamp(asked), None if ended is None else stamp(ended))

    def gql(self, query, variables):
        if query.startswith("mutation"):
            self.assertFalse(tc.READ_ONLY, "check wrote to Linear")
            self.writes += 1
            if self.fail_on and self.fail_on in query:
                raise tc.Failure("Linear unreachable: test")
            if "issueUpdate" in query:
                self.state = variables["s"]
            else:
                new = variables["i"]
                if new.get("id") in [c["id"] for c in self.comments]:
                    raise tc.Failure(tc.CONFLICT)
                self.comments.append({"id": new.get("id", str(len(self.comments))), "body": new["body"], "createdAt": stamp()})
            return {}
        return {"issue": {"id": "uuid-1", "identifier": "MXR-1", "title": "Việc", "trashed": None, "team": {"states": {"nodes": STATES}},
                          "state": next(s for s in STATES if s["type"] == self.state),
                          "comments": {"nodes": list(self.comments), "pageInfo": {"hasNextPage": False, "endCursor": None}}}}

    def gh(self, *args):
        return self.search

    def facts(self, url):
        state, checks = self.prs.get(url, ("NOT_FOUND", "UNKNOWN"))
        return {"url": url, "state": state, "checks": checks, "why": "test"}

    def run_cli(self, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            try:
                code = tc.main(list(argv))
            except SystemExit as e:
                code = e.code
        tc.READ_ONLY = False
        self.out = out.getvalue()
        return code

    def claim(self, thread, *kind):
        self.assertEqual(self.run_cli("claim", "MXR-1", "--agent", "A", "--thread", thread, *(kind or ("--repo", "o/r"))), 0, self.out)

    def check(self, code, *texts):
        before = (self.state, len(self.comments), self.writes)
        self.assertEqual(self.run_cli("check", "MXR-1"), code, self.out)
        for text in texts:
            self.assertIn(text, self.out)
        self.assertEqual(before, (self.state, len(self.comments), self.writes))

    def backdate(self, minutes):
        self.comments[-1]["createdAt"] = stamp(minutes)


class Threads(Case):
    def expect(self, name, state):
        got = tc.thread_state(name)
        self.assertEqual(got[0], state, got)

    def test_basic(self):
        self.expect("live", "ACTIVE")
        self.expect("dead", "STOPPED")
        self.expect("missing", "UNKNOWN")

    def test_never_stopped_while_something_is_pending(self):
        done = ("completed", 200, 180)
        self.thread("asks", done)
        self.sql("insert into orchestration_v2_projection_runtime_requests values('asks','pending')")
        self.expect("asks", "ACTIVE")
        self.thread("parent", done)
        self.thread("kid", ("running", 3, None), payload={"lineage": {"parentThreadId": "parent"}})
        self.expect("parent", "ACTIVE")
        self.thread("watch", done, payload={"pullRequests": [{"watch": {"until": "merged"}, "snapshot": {"state": "open"}}]})
        self.expect("watch", "ACTIVE")
        self.thread("shell", done)
        self.sql("insert into orchestration_v2_projection_turn_items values('shell','command_execution','running')")
        self.expect("shell", "UNKNOWN")

    def test_doubt_is_unknown(self):
        self.thread("odd", ("hibernating", 5, None))
        self.expect("odd", "UNKNOWN")
        self.thread("silent", ("running", 500, None), updated=400)
        self.expect("silent", "UNKNOWN")
        self.thread("new")
        self.expect("new", "UNKNOWN")
        self.server(False)
        self.expect("live", "UNKNOWN")
        self.expect("dead", "STOPPED")

    def test_schema_change_or_no_database(self):
        self.sql("alter table orchestration_v2_projection_runs rename column status to phase")
        self.expect("dead", "UNKNOWN")
        os.remove(self.dir.name + "/statev2.sqlite")
        self.expect("dead", "UNKNOWN")


class Done(Case):
    def test_each_missing_part_refuses(self):
        self.claim("live", "--no-pr", "chỉ sửa cấu hình máy")
        for i in range(0, len(EVIDENCE), 2):
            args = EVIDENCE[:i] + EVIDENCE[i + 2:]
            self.assertEqual(self.run_cli("done", "MXR-1", "--thread", "live", "--no-pr", "chỉ sửa cấu hình", *args), tc.REFUSED, self.out)
            self.assertIn(EVIDENCE[i], self.out)
        self.assertEqual(self.run_cli("done", "MXR-1", "--thread", "live", *EVIDENCE), tc.REFUSED)
        self.assertEqual((self.state, len(self.comments)), ("started", 1))
        self.assertEqual(self.run_cli("done", "MXR-1", "--thread", "live", "--no-pr", "chỉ sửa cấu hình", *EVIDENCE), 0, self.out)
        self.check(0, "✅ KHỚP", "290 test pass")

    def test_pull_request_must_back_it(self):
        self.claim("live")
        for facts in (("OPEN", "PASS"), ("MERGED", "FAIL"), ("MERGED", "PENDING"), ("UNKNOWN", "UNKNOWN"), ("NOT_FOUND", "UNKNOWN")):
            self.prs[PR % 1] = facts
            self.assertEqual(self.run_cli("done", "MXR-1", "--thread", "live", "--pr", PR % 1, *EVIDENCE), tc.REFUSED, facts)
        self.prs[PR % 1] = ("MERGED", "PASS")
        self.assertEqual(self.run_cli("done", "MXR-1", "--thread", "live", "--pr", PR % 1, *EVIDENCE), 0, self.out)
        self.check(0, "MERGED, CI PASS")

    def test_cannot_hide_a_known_pull_request(self):
        self.claim("live")
        self.prs[PR % 7] = ("OPEN", "PASS")
        self.assertEqual(self.run_cli("pr", "MXR-1", PR % 7, "--thread", "live"), 0, self.out)
        self.assertEqual(self.run_cli("done", "MXR-1", "--thread", "live", "--no-pr", "không cần đâu mà", *EVIDENCE), tc.REFUSED)
        self.assertIn("pull/7", self.out)

    def test_empty_words_are_not_evidence_but_short_facts_are(self):
        self.claim("live", "--no-pr", "chỉ sửa cấu hình")
        base = ["done", "MXR-1", "--thread", "live", "--no-pr", "chỉ sửa cấu hình", "--did", "sửa tên", "--left", "không có"]
        self.assertEqual(self.run_cli(*base, "--ran", "xong", "--result", "pass"), tc.REFUSED)
        self.assertEqual(self.run_cli(*base, "--ran", "full CI", "--result", "xanh hết"), 0, self.out)

    def test_release_needs_a_note(self):
        self.claim("live")
        self.assertEqual(self.run_cli("release", "MXR-1", "--thread", "live"), 2)
        self.assertEqual(self.run_cli("release", "MXR-1", "--thread", "live", "--note", "mới sửa xong phần tên"), 0)
        self.claim("dead")
        self.assertIn("mới sửa xong phần tên", self.out)


class Scenes(Case):
    def test_1_claimed_then_gone(self):
        self.claim("dead", "--no-pr", "việc trên máy này")
        self.check(tc.MISMATCH, "Thread STOPPED", "đã dừng")

    def test_2_claimed_but_nothing_done(self):
        self.claim("dead")
        self.check(tc.MISMATCH, "không thấy PR nào")
        self.comments.clear(); self.state = "backlog"
        self.claim("live")
        self.check(0, "không thấy PR nào")
        self.backdate(300)
        self.check(tc.MISMATCH, "không thấy PR nào")

    def test_3_merged_but_not_closed(self):
        self.claim("live")
        self.search = ([{"url": PR % 3, "title": "fix: x", "body": "For MXR-1.", "headRefName": "b"},
                        {"url": PR % 4, "title": "MXR-11 other", "body": None, "headRefName": "b"}], None)
        self.prs[PR % 3] = ("MERGED", "PASS")
        self.check(tc.MISMATCH, "PR đã merge hết")
        self.assertNotIn("#4", self.out)

    def test_4_done_but_red(self):
        self.claim("live")
        self.prs[PR % 1] = ("MERGED", "PASS")
        self.assertEqual(self.run_cli("done", "MXR-1", "--thread", "live", "--pr", PR % 1, *EVIDENCE), 0)
        self.prs[PR % 1] = ("MERGED", "FAIL")
        self.check(tc.MISMATCH, "check đỏ")
        self.prs[PR % 1] = ("OPEN", "NONE")
        self.check(tc.MISMATCH, "chưa merge")

    def test_4b_dragged_to_done_by_hand(self):
        self.state = "completed"
        self.check(tc.MISMATCH, "không có bằng chứng")

    def test_5_abandoned_and_wanted(self):
        self.claim("dead")
        self.assertEqual(self.run_cli("claim", "MXR-1", "--agent", "B", "--thread", "live", "--repo", "o/r"), tc.HELD)
        self.assertIn("Thread STOPPED", self.out)
        self.assertIn("ask the owner", self.out)

    def test_6_linear_fails_after_the_code_changed(self):
        self.claim("dead")
        self.prs[PR % 1] = ("OPEN", "PASS")
        self.run_cli("pr", "MXR-1", PR % 1, "--thread", "dead")
        self.fail_on = "issueUpdate"
        self.assertEqual(self.run_cli("release", "MXR-1", "--thread", "dead", "--note", "code đã push rồi"), 1)
        self.assertIn("UNKNOWN", self.out)
        self.check(tc.MISMATCH, "đã có code nhưng việc vẫn bị giữ")

    def test_6b_only_half_of_done_landed(self):
        self.claim("live", "--no-pr", "việc trên máy này")
        self.fail_on = "commentCreate"
        self.assertEqual(self.run_cli("done", "MXR-1", "--thread", "live", "--no-pr", "việc trên máy", *EVIDENCE), 1)
        self.check(tc.MISMATCH, "chưa được đóng bằng bằng chứng")

    def test_6c_only_half_of_claim_landed(self):
        self.fail_on = "issueUpdate"
        self.assertEqual(self.run_cli("claim", "MXR-1", "--agent", "A", "--thread", "live", "--repo", "o/r"), 1)
        self.check(tc.MISMATCH, "đang bị giữ nhưng Linear ghi Backlog")

    def test_no_false_alarm(self):
        self.claim("live", "--no-pr", "chỉ sửa tài liệu trên máy")
        self.backdate(600)
        self.check(0, "✅ KHỚP", "không cần PR")

    def test_working_with_an_open_pull_request_is_fine(self):
        self.claim("live")
        self.prs[PR % 1] = ("OPEN", "PASS")
        self.run_cli("pr", "MXR-1", PR % 1, "--thread", "live")
        self.check(0, "✅ KHỚP")

    def test_unreadable_sources_are_unknown(self):
        self.claim("missing", "--no-pr", "việc trên máy này")
        self.check(tc.UNSURE, "Thread UNKNOWN", "❔")
        self.assertNotIn("đã dừng", self.out)
        self.comments.clear(); self.state = "backlog"
        self.claim("live")
        self.search = (None, "network down")
        self.check(tc.UNSURE, "không tìm được hết PR")
        self.assertNotIn("không thấy PR nào", self.out)


if __name__ == "__main__":
    unittest.main()
