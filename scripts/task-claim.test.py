#!/usr/bin/env python3
"""Offline tests of task-claim: a fake Linear, a fake T3 database and fake GitHub facts. No network, writes nothing outside a temp dir."""
import contextlib, datetime, importlib.machinery, importlib.util, io, json, os, sqlite3, sys, tempfile, unittest

sys.dont_write_bytecode = True
LOADER = importlib.machinery.SourceFileLoader("task_claim", os.path.join(os.path.dirname(os.path.abspath(__file__)), "task-claim"))
tc = importlib.util.module_from_spec(importlib.util.spec_from_loader("task_claim", LOADER))
LOADER.exec_module(tc)
REAL_LOAD_PROJECTS = tc.load_projects
REAL_FACTS = tc.pr_facts
STATES = [{"id": t, "name": n, "type": t} for t, n in (("backlog", "Backlog"), ("started", "Doing"), ("completed", "Done"))] + [{"id": "watching", "name": "Watching", "type": "started"}, {"id": "verify", "name": "Verify", "type": "started"}]
PR = "https://github.com/o/r/pull/%d"
EVIDENCE = ["--did", "sửa tên bị lặp", "--ran", "scripts/test.sh", "--result", "290 test pass", "--left", "không có"]


def stamp(minutes=0):
    return (datetime.datetime.utcnow() - datetime.timedelta(minutes=minutes)).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


class Case(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        tc.T3_DATA, tc.READ_ONLY = self.dir.name, False
        tc.load_projects = dict
        self.server(True)
        db = self.db()
        db.executescript("""create table orchestration_v2_projection_threads(thread_id,updated_at,archived_at,deleted_at,payload_json);
          create table orchestration_v2_projection_runs(thread_id,ordinal,status,requested_at,completed_at);
          create table orchestration_v2_projection_runtime_requests(thread_id,status);
          create table orchestration_v2_projection_turn_items(thread_id,type,status);""")
        db.commit()
        self.state, self.comments, self.writes, self.fail_on = "backlog", [], 0, None
        self.prs, self.search = {}, ([], None)
        self.ended, self.elsewhere, self.unreadable, self.seen_state = {}, [], None, None
        tc.gql, tc.gh, tc.pr_facts = self.gql, self.gh, self.facts
        self.thread("live", ("running", 5, None))
        self.thread("dead", ("completed", 3200, 3180))
        self.thread("resting", ("completed", 400, 380))

    @property
    def state(self):
        return self.now_state

    @state.setter
    def state(self, value):
        """Setting it is a move in Linear, by the tool or by hand."""
        self.now_state, self.moved_at = value, stamp()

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
        if self.unreadable and self.unreadable in query:
            raise tc.Failure("Linear unreachable: test")
        page = {"hasNextPage": False, "endCursor": None}
        if "stateHistory" in query:
            return {"issue": {"stateHistory": {"nodes": [{"startedAt": self.moved_at, "endedAt": None, "state": {"name": self.seen_state or next(s["name"] for s in STATES if s["id"] == self.state)}}]}}}
        if "contains:$text" in query:
            return {"comments": {"nodes": [{"body": b, "issue": {"identifier": k}} for k, b in self.elsewhere if variables["text"] in b], "pageInfo": page}}
        return {"issue": {"id": "uuid-1", "identifier": "MXR-1", "title": "Việc", "trashed": None, "team": {"states": {"nodes": STATES}},
                          "state": next(s for s in STATES if s["id"] == self.state),
                          "comments": {"nodes": list(self.comments), "pageInfo": {"hasNextPage": False, "endCursor": None}}}}

    def gh(self, *args):
        return self.search

    def facts(self, url):
        state, checks = self.prs.get(url, ("NOT_FOUND", "UNKNOWN"))
        return {"url": url, "state": state, "checks": checks, "why": "test", "ended_at": self.ended.get(url)}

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


class Resting(Case):
    """A turn that ended is not a task put down: the thread may wait for the owner's answer."""
    def test_waiting_for_the_owner_is_no_mismatch_for_a_day(self):
        self.claim("resting")
        self.backdate(300)
        self.check(0, "✅ KHỚP", "Thread RESTING", "không thấy PR nào")

    def test_open_pull_request_while_resting_is_fine(self):
        self.claim("resting")
        self.prs[PR % 1] = ("OPEN", "PASS")
        self.run_cli("pr", "MXR-1", PR % 1, "--thread", "resting")
        self.check(0, "✅ KHỚP")

    def test_merged_work_left_in_doing_is_still_flagged(self):
        self.claim("resting")
        self.prs[PR % 1] = ("MERGED", "PASS")
        self.run_cli("pr", "MXR-1", PR % 1, "--thread", "resting")
        self.check(tc.MISMATCH, "PR đã merge hết")

    def test_only_a_finished_recent_open_thread_rests(self):
        self.expect_state("resting", "RESTING")
        self.thread("day-old", ("completed", 1500, 1445))
        self.thread("failed", ("failed", 60, 50))
        self.thread("settled", ("completed", 60, 50), payload={"settledOverride": "settled"})
        self.thread("archived", ("completed", 60, 50))
        self.sql("update orchestration_v2_projection_threads set archived_at=? where thread_id='archived'", stamp())
        for name in ("day-old", "failed", "settled", "archived", "dead"):
            self.expect_state(name, "STOPPED")

    def expect_state(self, name, state):
        self.assertEqual(tc.thread_state(name)[0], state, name)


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

    def test_reopened_task_cannot_close_on_old_evidence(self):
        self.claim("live", "--no-pr", "chỉ sửa cấu hình")
        done = ["done", "MXR-1", "--thread", "live", "--no-pr", "chỉ sửa cấu hình", *EVIDENCE]
        self.assertEqual(self.run_cli(*done), 0, self.out)
        self.backdate(60)
        self.state = "started"
        self.assertEqual(self.run_cli(*done), tc.NOT_CLAIMABLE, self.out)
        self.assertIn("REOPENED", self.out)
        self.assertEqual(self.state, "started")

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
        self.check(tc.MISMATCH, "đã có code nhưng việc vẫn bị giữ")
        self.fail_on = "issueUpdate"
        self.assertEqual(self.run_cli("release", "MXR-1", "--thread", "dead", "--note", "code đã push rồi"), 1)
        self.assertIn("UNKNOWN", self.out)
        self.check(tc.MISMATCH, "không thread nào giữ")

    def test_6b_done_whose_record_failed_changes_nothing(self):
        self.claim("live", "--no-pr", "việc trên máy này")
        self.fail_on = "commentCreate"
        self.assertEqual(self.run_cli("done", "MXR-1", "--thread", "live", "--no-pr", "việc trên máy", *EVIDENCE), 1)
        self.assertEqual((self.state, len(self.comments)), ("started", 1))
        self.check(0)
        self.state = "completed"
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


class Register(Case):
    """add, update, the notes printed by claim, and pull requests that no issue covers."""
    ADD = ["add", "Bấm Settings lần đầu không mở", "--repo", "o/r", "--why", "user bấm hai lần mới mở"]
    NO_SPEC = ["--no-spec", "sửa lỗi nhỏ"]

    def setUp(self):
        super().setUp()
        tc.load_projects = lambda: {"o/r": "App"}
        self.issues, self.sha, self.late, self.created = [], "aaaaaaa1", None, []
        self.description, self.remotes = "", []
        tc.git_remotes = lambda: self.remotes
        base = tc.gql
        def gql(query, variables):
            if "projects(" in query:
                return {"projects": {"nodes": [{"id": "p1", "name": "App", "teams": {"nodes": [{"id": "t1", "states": {"nodes": STATES}}]}}]}}
            if "issueCreate" in query:
                self.assertFalse(tc.READ_ONLY)
                if self.late:
                    self.issues.append(self.late)
                node = dict(number=max([i["number"] for i in self.issues] or [0]) + 1, title=variables["i"]["title"])
                node.update(identifier="MXR-%d" % node["number"], state={"name": "Backlog", "type": "backlog"}, updatedAt=stamp())
                self.issues.append(node); self.created.append(variables["i"])
                return {"issueCreate": {"issue": {"identifier": node["identifier"], "number": node["number"], "url": "u"}}}
            if "project:{id" in query:
                return {"issues": {"nodes": list(self.issues), "pageInfo": {"hasNextPage": False, "endCursor": None}}}
            if "description:$d" in query:
                self.writes += 1; self.description = variables["d"]
                return {}
            if "filter:$where" in query:
                return {"issues": {"nodes": [{"identifier": "MXR-1", "trashed": None}], "pageInfo": {"hasNextPage": False, "endCursor": None}}}
            data = base(query, variables)
            if "issue" in data:
                data["issue"]["description"] = self.description
            return data
        tc.gql = gql
        self.listed = ([], None)
        def gh(*args):
            if args[0] == "api":
                return (None, "HTTP 500") if self.sha is None else ([{"sha": self.sha}] if self.sha else [], None)
            return self.listed if any("created:" in a for a in args) else self.search
        tc.gh = gh

    def issue(self, n, title, kind="backlog"):
        return {"number": n, "identifier": "MXR-%d" % n, "title": title, "updatedAt": stamp(), "state": {"name": kind, "type": kind}}

    def test_must_read_the_list_before_adding(self):
        self.issues = [self.issue(4, "Nút Settings hỏng"), self.issue(5, "Việc khác")]
        self.assertEqual(self.run_cli(*self.ADD, *self.NO_SPEC, "--done-when", "bấm 1 lần là mở"), tc.NOT_ADDED)
        self.assertIn("MXR-4", self.out); self.assertIn("--seen 5", self.out); self.assertEqual(self.created, [])
        self.assertEqual(self.run_cli(*self.ADD, *self.NO_SPEC, "--done-when", "bấm 1 lần là mở", "--seen", "4"), tc.NOT_ADDED)
        self.assertEqual(self.created, [])
        self.assertEqual(self.run_cli(*self.ADD, *self.NO_SPEC, "--done-when", "bấm 1 lần là mở", "--seen", "5"), 0, self.out)
        self.assertIn("MXR-6", self.out); self.assertIn("not claimed", self.out)
        self.assertEqual((self.created[0]["projectId"], self.created[0]["stateId"]), ("p1", "backlog"))

    def test_the_later_of_two_simultaneous_twins_is_told(self):
        self.late = self.issue(1, "Settings không mở")
        self.assertEqual(self.run_cli(*self.ADD, *self.NO_SPEC, "--done-when", "bấm 1 lần là mở", "--seen", "0"), tc.NOT_ADDED)
        self.assertIn("MXR-1", self.out); self.assertIn("MXR-2", self.out)

    def test_needs_a_done_condition_unless_later(self):
        self.assertEqual(self.run_cli(*self.ADD, "--seen", "0"), 2)
        self.assertEqual(self.run_cli(*self.ADD, *self.NO_SPEC, "--seen", "0", "--done-when", "xong"), 2)
        self.assertEqual(self.run_cli("add", "Đủ tên", "--repo", "o/r", "--seen", "0", "--later"), 2)
        self.assertEqual(self.run_cli(*self.ADD, "--seen", "0", "--later"), 0, self.out)
        self.description = self.created[0]["description"]
        self.claim("live"); self.assertIn("INCOMPLETE", self.out)
        self.assertEqual(self.run_cli("update", "MXR-1", "--thread", "live", *self.NO_SPEC, "--done-when", "bấm 1 lần là mở"), 0, self.out)
        self.claim("live"); self.assertNotIn("INCOMPLETE", self.out)
        self.assertIn("user bấm hai lần", self.description)

    def test_repo_without_a_project_needs_no_issue(self):
        self.assertEqual(self.run_cli("add", "Tên việc", "--repo", "o/none", "--why", "lý do đây", "--done-when", "chạy được", *self.NO_SPEC), tc.NO_PROJECT)
        self.assertIn("go on", self.out)
        self.assertEqual(self.created, [])

    def test_a_missing_list_is_an_error_not_an_exemption(self):
        tc.load_projects, tc.PROJECTS_FILE = REAL_LOAD_PROJECTS, self.dir.name + "/none.json"
        self.assertEqual(self.run_cli(*self.ADD, *self.NO_SPEC, "--done-when", "mở được"), 1, self.out)
        self.assertIn("UNKNOWN", self.out)
        self.assertEqual(self.run_cli("check"), tc.UNSURE, self.out)
        self.assertIn("cannot read the list", self.out)

    def test_the_folder_decides_the_repo(self):
        words = ["add", "Tên việc", "--why", "lý do đây", "--done-when", "chạy được", *self.NO_SPEC, "--seen", "0"]
        self.assertEqual(self.run_cli(*words, "--repo", "folder-name"), 2)
        self.remotes = ["x/other", "O/R"]
        self.assertEqual(self.run_cli(*words, "--repo", "o/typo"), 0, self.out)
        self.assertEqual(self.run_cli(*words[:-1], "1"), 0, self.out)
        self.assertEqual(self.run_cli("add", "MXR-5", *words[2:]), 2)
        self.assertIn("run claim", self.out)

    def test_spec_change_is_told_until_reconciled(self):
        spec = "docs/specs/2026-01-01-x.md#phần 2"
        self.assertEqual(self.run_cli(*self.ADD, "--done-when", "mở được", "--spec", spec, "--seen", "0"), 0, self.out)
        self.description = self.created[0]["description"]
        self.claim("live"); self.assertNotIn("SPEC", self.out)
        self.sha = "bbbbbbb2"
        self.claim("live"); self.assertIn("SPEC CHANGED", self.out)
        self.check(tc.UNSURE, "spec đã đổi")
        self.assertEqual(self.run_cli("update", "MXR-1", "--thread", "dead", "--spec", spec), tc.HELD)
        self.assertEqual(self.run_cli("update", "MXR-1", "--thread", "live", "--spec", spec), 0, self.out)
        self.claim("live"); self.assertNotIn("SPEC", self.out)
        self.assertEqual(self.description.count("Spec"), 1)
        self.sha = None
        self.claim("live"); self.assertIn("SPEC UNKNOWN", self.out)

    def test_a_missing_spec_is_never_silent(self):
        words, spec = [*self.ADD, "--done-when", "mở được", "--seen", "0"], "docs/specs/x.md#phần 1"
        self.assertEqual(self.run_cli(*words), 2)
        self.assertIn("--no-spec", self.out)
        self.assertEqual(self.run_cli(*words, "--no-spec", "không"), 2)
        self.assertEqual(self.run_cli(*words, "--spec", " "), 2)
        self.assertEqual(self.run_cli(*words, *self.NO_SPEC, "--spec", spec), 2)
        self.assertEqual(self.created, [])
        self.assertEqual(self.run_cli(*words, *self.NO_SPEC), 0, self.out)
        self.description = self.created[0]["description"]
        self.assertIn("sửa lỗi nhỏ", self.description)
        self.claim("live"); self.assertNotIn("INCOMPLETE", self.out)

    def test_claim_tells_a_missing_spec_until_settled(self):
        self.description, spec = "**Xong khi:** mở được", "docs/specs/x.md#phần 1"
        self.claim("live"); self.assertIn("INCOMPLETE: no spec", self.out)
        update = ["update", "MXR-1", "--thread", "live"]
        self.assertEqual(self.run_cli(*update, "--spec", spec, *self.NO_SPEC), 2)
        self.assertEqual(self.run_cli(*update, *self.NO_SPEC), 0, self.out)
        self.claim("live"); self.assertNotIn("INCOMPLETE", self.out)
        # One answer at a time: a spec written later replaces "no spec", and the reverse.
        self.assertEqual(self.run_cli(*update, "--spec", spec, "--repo", "o/r"), 0, self.out)
        self.assertNotIn("Không có spec", self.description); self.assertIn(spec, self.description)
        self.assertEqual(self.run_cli(*update, *self.NO_SPEC), 0, self.out)
        self.assertNotIn(spec, self.description); self.assertIn("mở được", self.description)

    def test_board_shows_pull_requests_without_an_issue(self):
        def pr(n, title, bot=False):
            return {"url": PR % n, "title": title, "body": "", "headRefName": "b", "author": {"is_bot": bot}}
        self.claim("live")
        self.prs = {PR % n: ("OPEN", "PASS") for n in (1, 2, 3, 4)}
        self.run_cli("pr", "MXR-1", PR % 1, "--thread", "live")
        self.listed = ([pr(1, "recorded"), pr(2, "fix MXR-9"), pr(3, "forgotten"), pr(4, "bump", True)], None)
        self.assertEqual(self.run_cli("check"), tc.MISMATCH, self.out)
        self.assertIn("pull/3", self.out)
        for n in (2, 4):
            self.assertNotIn("pull/%d" % n, self.out)
        self.assertNotIn("không có issue: " + PR % 1, self.out)
        gql = tc.gql
        def broken(query, variables):
            if "issue(id:$id){id identifier" in query:
                raise tc.Failure("one issue is unreadable")
            return gql(query, variables)
        tc.gql = broken
        self.assertEqual(self.run_cli("check"), tc.UNSURE, self.out)
        self.assertNotIn("PR không có issue", self.out)
        tc.gql = gql
        self.listed = (None, "network down")
        self.assertEqual(self.run_cli("check"), tc.UNSURE, self.out)


class Finish(Case):
    """`done` and `release`: the end record locks the round, the state follows it."""

    def done(self, *argv, thread="live"):
        return self.run_cli("done", "MXR-1", "--thread", thread, *argv, *EVIDENCE)

    def test_unknown_ci_refuses(self):
        self.claim("live")
        self.prs[PR % 1] = ("MERGED", "UNKNOWN")
        self.assertEqual(self.done("--pr", PR % 1), tc.REFUSED, self.out)
        self.assertIn("CI is UNKNOWN", self.out)
        self.prs[PR % 1] = ("MERGED", "NONE")
        self.assertEqual(self.done("--pr", PR % 1), 0, self.out)

    def test_unknown_ci_closes_when_the_owner_says_so(self):
        self.claim("live")
        self.prs[PR % 1] = ("MERGED", "UNKNOWN")
        self.assertEqual(self.done("--pr", PR % 1, "--owner-approved", "đóng đi"), 0, self.out)

    def take_over(self, claim=True):
        self.assertEqual(self.run_cli("release", "MXR-1", "--thread", "live", "--note", "owner cho làm thay", "--owner-approved", "ok"), 0, self.out)
        if claim:
            self.claim("live")

    def during_evidence(self, action):
        def facts(url):
            tc.pr_facts = self.facts
            action()
            return self.facts(url)
        self.prs[PR % 1] = ("MERGED", "PASS")
        tc.pr_facts = facts

    def test_takeover_while_gathering_evidence(self):
        self.claim("dead")
        self.during_evidence(self.take_over)
        self.assertEqual(self.done("--pr", PR % 1, thread="dead"), tc.HELD, self.out)
        self.assertEqual((self.state, len(self.comments)), ("started", 3))
        self.assertIn("Mã thread: `live`", self.out)

    def test_released_by_another_while_gathering_evidence(self):
        self.claim("dead")
        self.during_evidence(lambda: self.take_over(claim=False))
        self.assertEqual(self.done("--pr", PR % 1, thread="dead"), tc.NOT_CLAIMABLE, self.out)
        self.assertEqual((self.state, len(self.comments)), ("backlog", 2))

    def test_claimed_between_the_record_and_the_move(self):
        self.claim("dead", "--no-pr", "việc trên máy này")
        write = tc.add_comment
        self.addCleanup(setattr, tc, "add_comment", write)

        def then_claimed(issue, n, kind, text):
            tc.add_comment = write
            wrote = write(issue, n, kind, text)
            self.assertEqual(self.run_cli("claim", "MXR-1", "--agent", "B", "--thread", "live", "--repo", "o/r", "--owner-approved", "ok"), 0, self.out)
            return wrote
        tc.add_comment = then_claimed
        self.assertEqual(self.done("--no-pr", "việc trên máy", thread="dead"), tc.HELD, self.out)
        self.assertEqual((self.state, len(self.comments)), ("started", 3))

    def half(self, *command):
        self.claim("live", "--no-pr", "việc trên máy này")
        self.fail_on = "issueUpdate"
        self.assertEqual(self.run_cli(*command), 1, self.out)
        self.assertEqual((self.state, len(self.comments)), ("started", 2))
        self.check(tc.MISMATCH, "không thread nào giữ", "chưa chuyển trạng thái")
        self.fail_on = None

    DONE = ("done", "MXR-1", "--thread", "live", "--no-pr", "việc trên máy", *EVIDENCE)
    RELEASE = ("release", "MXR-1", "--thread", "live", "--note", "mới xong một nửa")

    def test_rerun_finishes_only_the_move(self):
        for command, state in ((self.DONE, "completed"), (self.RELEASE, "backlog")):
            self.comments.clear(); self.state = "backlog"
            self.half(*command)
            self.assertEqual(self.run_cli(*command), 0, self.out)
            self.assertEqual((self.state, len(self.comments)), (state, 2))

    def test_done_hands_over_a_report_for_the_owner(self):
        self.half(*self.DONE)
        self.assertNotIn("REPORT", self.out)
        self.assertEqual(self.run_cli(*self.DONE), 0, self.out)
        ended = self.comments[-1]["body"]
        self.assertIn("✅ MXR-1 Done: %s" % tc.field(ended, "Đã làm"), self.out)
        self.assertIn("Chưa kiểm: %s" % tc.field(ended, "Chưa kiểm"), self.out)
        self.assertIn("Đóng thread:", self.out)

    def test_release_is_not_reported_as_done(self):
        self.claim("live", "--no-pr", "việc trên máy này")
        self.assertEqual(self.run_cli(*self.RELEASE), 0, self.out)
        self.assertNotIn("REPORT", self.out)

    def test_rerun_after_the_reply_of_the_record_was_lost(self):
        self.claim("live", "--no-pr", "việc trên máy này")

        def lost(query, variables):
            result = self.gql(query, variables)
            if "commentCreate" in query:
                raise tc.Failure("Linear unreachable: reply lost")
            return result
        tc.gql = lost
        self.assertEqual(self.run_cli(*self.DONE), 1)
        self.assertEqual((self.state, len(self.comments)), ("started", 2))
        tc.gql = self.gql
        self.assertEqual(self.run_cli(*self.DONE), 0, self.out)
        self.assertEqual((self.state, len(self.comments)), ("completed", 2))

    def test_rerun_is_for_the_same_thread_and_command(self):
        self.half(*self.DONE)
        self.assertEqual(self.run_cli("done", "MXR-1", "--thread", "dead", "--no-pr", "việc trên máy", *EVIDENCE), tc.NOT_CLAIMABLE)
        self.assertEqual(self.run_cli(*self.RELEASE), tc.NOT_CLAIMABLE)
        self.assertEqual((self.state, len(self.comments)), ("started", 2))

    def test_rerun_after_a_new_claim_changes_nothing(self):
        self.half(*self.DONE)
        self.assertEqual(self.run_cli("claim", "MXR-1", "--agent", "B", "--thread", "dead", "--repo", "o/r", "--owner-approved", "ok"), 0, self.out)
        self.assertEqual(self.run_cli(*self.DONE), tc.HELD, self.out)
        self.assertEqual((self.state, len(self.comments)), ("started", 3))

    def test_rerun_does_not_close_a_reopened_task(self):
        self.claim("live", "--no-pr", "việc trên máy này")
        self.assertEqual(self.run_cli(*self.DONE), 0, self.out)
        self.state = "backlog"
        self.assertEqual(self.run_cli(*self.DONE), tc.NOT_CLAIMABLE, self.out)
        self.assertEqual(self.state, "backlog")

    def test_abandoned_pull_request_does_not_block(self):
        self.claim("live")
        self.prs = {PR % 10: ("CLOSED", "FAIL"), PR % 11: ("MERGED", "PASS")}
        for n in (10, 11):
            self.assertEqual(self.run_cli("pr", "MXR-1", PR % n, "--thread", "live"), 0, self.out)
        self.check(tc.MISMATCH, "PR đã merge hết")
        self.assertNotIn("check đỏ", self.out)
        self.assertEqual(self.done("--pr", PR % 10), tc.REFUSED)
        self.assertEqual(self.done("--no-pr", "không cần nữa đâu"), tc.REFUSED)
        kept = list(self.comments)
        self.assertEqual(self.done("--pr", PR % 11), 0, self.out)
        self.check(0, "✅ KHỚP")
        self.comments, self.state = kept, "started"
        self.assertEqual(self.done("--pr", PR % 10, "--pr", PR % 11), 0, self.out)
        self.assertIn("pull/10 (CLOSED", self.comments[-1]["body"])
        self.check(0, "✅ KHỚP", "PR #10 CLOSED")

    def test_done_with_only_closed_pull_requests_is_a_mismatch(self):
        self.claim("live")
        self.prs[PR % 10] = ("CLOSED", "NONE")
        self.assertEqual(self.done("--pr", PR % 10, "--owner-approved", "ok"), 0, self.out)
        self.check(tc.MISMATCH, "PR #10 chưa merge")

    def test_quick_reopen_cannot_close_on_old_evidence(self):
        self.claim("live", "--no-pr", "việc trên máy này")
        self.assertEqual(self.run_cli(*self.DONE), 0, self.out)
        self.state = "started"
        self.assertEqual(self.run_cli(*self.DONE), tc.NOT_CLAIMABLE, self.out)
        self.assertIn("REOPENED", self.out)
        self.assertEqual((self.state, len(self.comments)), ("started", 2))

    def test_late_rerun_is_fine_when_nothing_moved(self):
        self.half(*self.DONE)
        self.backdate(600)
        self.moved_at = stamp(700)
        self.assertEqual(self.run_cli(*self.DONE), 0, self.out)
        self.assertEqual((self.state, len(self.comments)), ("completed", 2))

    def test_unreadable_history_refuses_the_rerun(self):
        self.half(*self.DONE)
        self.unreadable = "stateHistory"
        self.assertEqual(self.run_cli(*self.DONE), 1, self.out)
        self.unreadable, self.seen_state = None, "Done"  # the history lags behind the state
        self.assertEqual(self.run_cli(*self.DONE), 1, self.out)
        gql = tc.gql
        for spans in ([], [{"startedAt": stamp(90), "endedAt": stamp(80)}]):
            tc.gql = lambda q, v: {"issue": {"stateHistory": {"nodes": spans}}} if "stateHistory" in q else gql(q, v)
            self.assertEqual(self.run_cli(*self.DONE), 1, self.out)
        self.assertEqual((self.state, len(self.comments)), ("started", 2))

    def test_held_outside_started_is_moved_first(self):
        for command, end in ((self.DONE, "completed"), (self.RELEASE, "backlog")):
            self.comments.clear(); self.state = "backlog"
            self.claim("live", "--no-pr", "việc trên máy này")
            self.state = "backlog"
            self.fail_on = "issueUpdate"
            self.assertEqual(self.run_cli(*command), 1, self.out)
            self.assertEqual((self.state, len(self.comments)), ("backlog", 1))
            self.fail_on = None
            self.assertEqual(self.run_cli(*command), 0, self.out)
            self.assertEqual((self.state, len(self.comments)), (end, 2))

    def test_loser_does_not_move_a_task_dragged_out_of_started(self):
        self.claim("dead")
        self.state = "backlog"
        self.during_evidence(lambda: self.take_over(claim=False))
        self.assertEqual(self.done("--pr", PR % 1, thread="dead"), tc.NOT_CLAIMABLE, self.out)
        self.assertEqual((self.state, len(self.comments)), ("backlog", 2))

    def test_loser_of_the_record_itself_moves_nothing(self):
        self.claim("dead", "--no-pr", "việc trên máy này")
        write = tc.add_comment
        self.addCleanup(setattr, tc, "add_comment", write)

        def too_late(*args):
            tc.add_comment = write
            self.take_over()
            return write(*args)
        tc.add_comment = too_late
        self.assertEqual(self.done("--no-pr", "việc trên máy", thread="dead"), tc.HELD, self.out)
        self.assertEqual((self.state, len(self.comments)), ("started", 3))

    def test_done_record_on_an_open_task_is_flagged(self):
        self.claim("live", "--no-pr", "việc trên máy này")
        self.assertEqual(self.run_cli(*self.DONE), 0, self.out)
        self.state = "backlog"
        self.check(0)
        self.moved_at = stamp(60)
        self.check(tc.MISMATCH, "đã ghi xong nhưng Linear vẫn ghi Backlog")
        self.unreadable = "stateHistory"
        self.check(tc.UNSURE, "không đọc được lịch sử trạng thái")
        self.unreadable = None
        self.assertEqual(self.run_cli(*self.DONE), 0, self.out)
        self.assertEqual(self.state, "completed")

    def second_round(self, state="MERGED", checks="PASS"):
        self.claim("live")
        self.prs[PR % 5], self.ended[PR % 5] = (state, checks), stamp(60)
        self.search = ([{"url": PR % 5, "title": "MXR-1 vòng trước", "body": "", "headRefName": "b"}], None)

    def test_pull_request_of_an_earlier_round(self):
        self.second_round()
        self.check(0, "PR #5 MERGED", "không thấy PR nào")
        self.assertNotIn("merge hết", self.out)
        self.assertEqual(self.done("--pr", PR % 5), tc.REFUSED, self.out)
        self.assertIn("before this claim", self.out)
        self.prs[PR % 6], self.ended[PR % 6] = ("MERGED", "PASS"), stamp(-1)
        self.assertEqual(self.done("--pr", PR % 6), 0, self.out)

    def test_earlier_round_does_not_deadlock_a_round_without_a_pull_request(self):
        for state in ("MERGED", "CLOSED"):
            self.comments.clear(); self.state = "backlog"
            self.second_round(state, "FAIL")
            self.check(0)
            self.assertEqual(self.done("--no-pr", "chỉ sửa cấu hình"), 0, self.out)


class Verify(Case):
    """Merged, and only the owner's eye is missing."""
    TRY = ("--try", "Bấm CPU rồi bấm ra ngoài: tile hết sáng là pass")

    def verify(self, *more, thread="live"):
        return self.run_cli("verify", "MXR-1", "--thread", thread, *(more or ("--pr", PR % 1, *EVIDENCE, *self.TRY)))

    def waiting(self, thread="live"):
        self.claim(thread)
        self.prs[PR % 1] = ("MERGED", "PASS")
        self.assertEqual(self.verify(thread=thread), 0, self.out)
        self.assertEqual(self.state, "verify")

    def test_tells_the_owner_what_to_try(self):
        self.waiting()
        for text in ("REPORT", "MXR-1", "sửa tên bị lặp", self.TRY[1], "Chưa kiểm: không có", "Đóng thread: chưa"):
            self.assertIn(text, self.out)

    def test_needs_merged_code_and_something_to_try(self):
        self.claim("live")
        self.prs[PR % 1] = ("OPEN", "PASS")
        self.assertEqual(self.verify(), tc.REFUSED, self.out)
        self.prs[PR % 1] = ("MERGED", "PASS")
        self.assertEqual(self.verify("--pr", PR % 1, *EVIDENCE), tc.REFUSED, self.out)
        self.assertIn("--try", self.out)
        self.assertEqual((self.state, len(self.comments)), ("started", 1))

    def test_owner_says_ok(self):
        self.waiting()
        self.assertEqual(self.run_cli("done", "MXR-1", "--thread", "live"), tc.REFUSED, self.out)
        self.assertIn("--owner-said", self.out)
        self.assertEqual(self.state, "verify")
        self.assertEqual(self.run_cli("done", "MXR-1", "--thread", "live", "--owner-said", "ok"), 0, self.out)
        self.assertEqual(self.state, "completed")
        self.assertIn("Bro duyệt: “ok”", self.comments[-1]["body"])
        self.assertIn("Bro duyệt: “ok”", self.out)
        self.check(0, "290 test pass", "MERGED, CI PASS")

    def test_owner_finds_a_fault(self):
        self.waiting()
        self.claim("live")
        self.assertEqual(self.state, "started")
        self.assertEqual(self.run_cli("done", "MXR-1", "--thread", "live", "--owner-said", "ok"), tc.REFUSED, "old evidence closed reopened work")
        self.assertEqual(self.verify(), 0, self.out)
        self.assertEqual(self.state, "verify")

    def test_waiting_is_not_a_mismatch_even_when_the_thread_stopped(self):
        self.waiting("dead")
        self.check(0, "✅ KHỚP", "chờ bro thử", self.TRY[1])

    def test_dragged_to_verify_by_hand(self):
        self.claim("live", "--no-pr", "việc trên máy này")
        self.state = "verify"
        self.check(tc.MISMATCH, "không ghi cần thử gì")

    def test_another_thread_cannot_move_it(self):
        self.waiting()
        self.assertEqual(self.verify(thread="dead"), tc.HELD, self.out)
        self.assertEqual(self.run_cli("claim", "MXR-1", "--agent", "B", "--thread", "dead", "--repo", "o/r"), tc.HELD)
        self.assertEqual(self.state, "verify")
        self.assertEqual(self.run_cli("done", "MXR-1", "--thread", "dead", "--owner-approved", "ok đóng đi"), 0, self.out)
        self.assertEqual(self.state, "completed")

    def test_failed_move_is_not_reported_as_waiting(self):
        self.claim("live")
        self.prs[PR % 1] = ("MERGED", "PASS")
        self.fail_on = "issueUpdate"
        self.assertEqual(self.verify(), 1, self.out)
        self.assertNotIn("REPORT", self.out)
        self.fail_on = None
        self.assertEqual(self.verify(), 0, self.out)
        self.assertEqual(self.state, "verify")

    def test_team_without_the_column(self):
        self.claim("live")
        self.prs[PR % 1] = ("MERGED", "PASS")
        column = STATES.pop()
        self.addCleanup(STATES.append, column)
        self.assertEqual(self.verify(), 1, self.out)
        self.assertIn("Verify", self.out)
        self.assertEqual((self.state, len(self.comments)), ("started", 1))


class Watch(Case):
    """Running already, and only time can tell whether it worked."""
    UNTIL = (datetime.date.today() + datetime.timedelta(days=7)).isoformat()
    PASS = "một tuần không phải tắt test bằng tay"

    def watch(self, *more, thread="live", until=UNTIL):
        return self.run_cli("watch", "MXR-1", "--thread", thread, "--until", until, "--no-pr", "commit thẳng main", *EVIDENCE, *(more or ("--pass-when", self.PASS)))

    def watching(self, thread="live"):
        self.claim(thread, "--no-pr", "việc trên máy này")
        self.assertEqual(self.watch(thread=thread), 0, self.out)
        self.assertEqual(self.state, "watching")

    def overdue(self):
        self.comments[-1]["body"] = self.comments[-1]["body"].replace(self.UNTIL, "2026-01-02")

    def test_tells_the_owner_until_when(self):
        self.watching()
        for text in ("REPORT", "MXR-1", self.UNTIL, self.PASS, "Đóng thread:"):
            self.assertIn(text, self.out)

    def test_needs_a_future_date_and_a_pass_condition(self):
        self.claim("live", "--no-pr", "việc trên máy này")
        for until in ("2026-01-02", "tuần sau", "2027-13-40", datetime.date.today().isoformat()):
            self.assertEqual(self.watch(until=until), 2, until)
        self.assertEqual(self.run_cli("watch", "MXR-1", "--thread", "live", "--no-pr", "commit thẳng main", *EVIDENCE, "--pass-when", self.PASS), 2)
        self.assertEqual(self.watch("--pass-when", "ok"), tc.REFUSED, self.out)
        self.assertEqual((self.state, len(self.comments)), ("started", 1))

    def test_check_gives_the_reason_for_no_pull_request(self):
        self.claim("live")
        self.assertEqual(self.watch(), 0, self.out)
        self.check(0, "không cần PR: commit thẳng main")

    def test_quiet_until_the_date_then_flagged(self):
        self.watching("dead")
        self.check(0, "✅ KHỚP", "theo dõi tới %s" % self.UNTIL, self.PASS)
        self.overdue()
        self.check(tc.MISMATCH, "quá hạn theo dõi")

    def test_done_needs_the_date_and_a_fresh_result(self):
        self.watching()
        done = ("done", "MXR-1", "--thread", "live")
        self.assertEqual(self.run_cli(*done, "--result", "0 lần phải tắt tay"), tc.REFUSED, self.out)
        self.assertIn(self.UNTIL, self.out)
        self.overdue()
        self.assertEqual(self.run_cli(*done), tc.REFUSED, "closed on what was known before the watching")
        self.assertIn("--result", self.out)
        self.assertEqual(self.state, "watching")
        self.assertEqual(self.run_cli(*done, "--result", "0 lần phải tắt tay"), 0, self.out)
        self.assertEqual(self.state, "completed")
        self.check(0, "0 lần phải tắt tay")

    def test_owner_may_end_it_early(self):
        self.watching()
        self.assertEqual(self.run_cli("done", "MXR-1", "--thread", "live", "--result", "ổn rồi, không lỗi", "--owner-said", "thôi đóng đi"), 0, self.out)
        self.assertEqual(self.state, "completed")

    def test_failed_watch_goes_back_to_doing(self):
        self.watching()
        self.claim("live")
        self.assertEqual(self.state, "started")

    def test_owner_may_move_a_task_of_another_thread_which_keeps_it(self):
        self.claim("live", "--no-pr", "việc trên máy này")
        self.assertEqual(self.watch(thread="dead"), tc.HELD, self.out)
        self.assertEqual(self.state, "started")
        self.assertEqual(self.watch("--pass-when", self.PASS, "--owner-approved", "chuyển sang Watching", thread="dead"), 0, self.out)
        self.assertEqual(self.state, "watching")
        self.assertIn("Owner cho phép: chuyển sang Watching", self.comments[-1]["body"])
        self.claim("live")

    def test_dragged_to_watching_by_hand(self):
        self.claim("live", "--no-pr", "việc trên máy này")
        self.state = "watching"
        self.check(tc.MISMATCH, "không ghi theo dõi tới ngày nào")


class PullRequestLines(Case):
    def test_rewritten_link_is_still_this_tasks(self):
        for line in ("🔗 PR: [o/r#7](%s)", "PR: <%s>", "🔗 PR: xem %s nhé", "PR: [%s](%s)"):
            self.comments.clear(); self.state = "backlog"
            self.claim("live")
            self.prs[PR % 7] = ("OPEN", "PASS")
            self.comments.append({"id": "x", "body": line.replace("%s", PR % 7), "createdAt": stamp(-1)})
            self.assertEqual(self.run_cli("done", "MXR-1", "--thread", "live", "--no-pr", "không cần đâu", *EVIDENCE), tc.REFUSED, line)
            self.assertIn("pull/7 belongs", self.out)

    def test_rewritten_evidence_and_escaped_names(self):
        self.assertEqual(tc.pr_links("Kết quả: a\nPR: [x](https://github.com/o/my\\_repo/pull/7) (MERGED)\nĐã làm: PR: %s" % (PR % 8)),
                         ["https://github.com/o/my_repo/pull/7"])
        self.claim("live", "--repo", "o/my_repo")
        self.comments[0]["body"] = self.comments[0]["body"].replace("my_repo", "my\\_repo")
        asked = []
        tc.gh = lambda *args: (asked.append(args), ([], None))[1]
        self.check(0)
        self.assertIn("o/my_repo", asked[0])


class ThreadPullRequests(Case):
    def link(self, source="created", title="fix: x", branch="b", **over):
        pr = {"source": source, "repository": "o/r", "linkedAt": stamp(-1), "url": PR % 2, "snapshot": {"state": "open", "title": title, "headBranch": branch}}
        pr.update(over)
        self.thread("two", ("running", 5, None), payload={"pullRequests": [pr]})
        self.prs[PR % 2] = ("OPEN", "PASS")
        self.prs[PR % 1] = ("MERGED", "PASS")
        self.claim("two")

    def done(self, *argv):
        return self.run_cli("done", "MXR-1", "--thread", "two", *argv, *EVIDENCE)

    def test_possible_pull_request(self):
        for source in ("created", "agent"):
            with self.subTest(source):
                self.sql("delete from orchestration_v2_projection_threads where thread_id='two'")
                self.comments.clear(); self.state = "backlog"
                self.link(source)
                self.backdate(300)
                self.check(tc.UNSURE, "❔ PR #2", "có thể thuộc việc này")
                self.assertNotIn("không thấy PR nào", self.out)
                self.assertEqual(self.done("--no-pr", "việc khác hẳn"), tc.REFUSED)
                self.assertIn("--owner-approved", self.out)
                self.assertEqual(self.done("--pr", PR % 1), tc.REFUSED, self.out)
                self.prs[PR % 2] = ("MERGED", "PASS")
                self.assertEqual(self.done("--pr", PR % 1), 0, self.out)

    def test_open_or_unreadable_possible_one_refuses_beside_a_merged_one(self):
        self.link()
        for state, code in (("OPEN", tc.REFUSED), ("UNKNOWN", tc.REFUSED), ("NOT_FOUND", tc.REFUSED), ("CLOSED", 0)):
            self.prs[PR % 2] = (state, "UNKNOWN")
            self.assertEqual(self.done("--pr", PR % 1), code, (state, self.out))
            if code:
                self.assertIn("pull/2 may belong", self.out)

    def test_owner_may_close_beside_an_open_possible_one(self):
        self.link()
        self.assertEqual(self.done("--pr", PR % 1, "--owner-approved", "ok"), 0, self.out)

    def test_recorded_on_another_issue_is_not_possible_here(self):
        self.link()
        for key, body, code in (("MXR-2", "🔗 PR: " + PR % 24, tc.UNSURE), ("MXR-2", "xem " + PR % 2, tc.UNSURE),
                                ("MXR-2", "🔗 PR: https://github.com/o/x/pull/2", tc.UNSURE), ("MXR-1", "🔗 PR: " + PR % 2, tc.UNSURE),
                                ("MXR-2", "🔗 PR: [o/r#2](%s)" % (PR % 2), 0)):
            self.elsewhere = [(key, body)]
            self.check(code)
        self.unreadable = "contains:$text"
        self.check(tc.UNSURE, "có thể thuộc việc này")
        self.assertEqual(self.done("--pr", PR % 1), tc.REFUSED)
        self.unreadable = None
        self.assertEqual(self.done("--pr", PR % 1), 0, self.out)

    def test_possible_one_that_ended_before_the_claim_is_ignored(self):
        self.link(snapshot={"state": "merged", "title": "fix", "headBranch": "b", "closedAt": stamp(90)})
        self.check(0, "không thấy PR nào")
        self.assertEqual(self.done("--no-pr", "việc khác hẳn"), 0, self.out)

    def test_owner_may_close_past_a_possible_one(self):
        self.link()
        self.assertEqual(self.done("--no-pr", "việc khác hẳn", "--owner-approved", "ok"), 0, self.out)

    def test_another_issues_pull_request_is_not_ours(self):
        self.link(title="MXR-2 other work")
        self.check(0, "không thấy PR nào")
        self.assertEqual(self.done("--no-pr", "việc khác hẳn"), 0, self.out)

    def test_another_teams_key_is_no_answer(self):
        self.link(title="UTF-8 output")
        self.check(tc.UNSURE, "có thể thuộc việc này")

    def test_naming_this_issue_makes_it_certain(self):
        self.link(source="agent", branch="feat/mxr-1-x")
        self.assertEqual(self.done("--pr", PR % 1), tc.REFUSED, self.out)
        self.assertIn("pull/2 belongs", self.out)

    def test_body_decides_when_github_answers(self):
        self.link()
        for body, code in (("For MXR-1.", tc.REFUSED), ("For MXR-2.", 0)):
            view = {"title": "fix: x", "body": body, "headRefName": "b"}
            tc.gh = lambda *args: (view, None) if args[:2] == ("pr", "view") else ([], None)
            self.assertEqual(self.done("--no-pr", "việc khác hẳn"), code, self.out)

    def test_unread_body_stays_possible(self):
        self.link(title="MXR-2 other work")
        tc.gh = lambda *args: (None, "network down") if args[:2] == ("pr", "view") else ([], None)
        self.check(tc.UNSURE, "có thể thuộc việc này")

    def test_links_of_other_work_are_ignored(self):
        for over in ({"source": "manual"}, {"repository": "o/other"}, {"linkedAt": stamp(60)}):
            with self.subTest(over):
                self.sql("delete from orchestration_v2_projection_threads where thread_id='two'")
                self.comments.clear(); self.state = "backlog"
                self.link(**over)
                self.check(0, "không thấy PR nào")


class Watching(Case):
    DONE = ("completed", 200, 180)

    def expect(self, name, state):
        got = tc.thread_state(name)
        self.assertEqual(got[0], state, (name, got))

    def test_pull_request_watch(self):
        for name, snapshot, state in (("none", None, "ACTIVE"), ("open", {"state": "open"}, "ACTIVE"),
                                      ("merged", {"state": "merged"}, "RESTING"), ("closed", {"state": "closed"}, "RESTING")):
            self.thread(name, self.DONE, payload={"pullRequests": [{"watch": {"wakes": 0}, "snapshot": snapshot}]})
            self.expect(name, state)
        self.server(False)
        self.expect("none", "UNKNOWN")
        self.expect("open", "UNKNOWN")
        self.expect("merged", "RESTING")

    def test_waiting_for_the_usage_limit_to_reset(self):
        self.sql("alter table orchestration_v2_projection_runs add column run_id")
        wait = {"runId": "limited-0", "resetAt": stamp(-60), "autoResume": True, "snooze": False}

        def add(name, *runs, **over):
            with contextlib.closing(self.db()) as db:
                db.execute("insert into orchestration_v2_projection_threads values(?,?,null,null,?)", (name, stamp(1), json.dumps({"limitRecovery": dict(wait, runId=name + "-0", **over)})))
                for i, (status, asked, ended) in enumerate(runs):
                    db.execute("insert into orchestration_v2_projection_runs values(?,?,?,?,?,?)", (name, i, status, stamp(asked), stamp(ended), "%s-%d" % (name, i)))
                db.commit()
        failed = ("failed", 200, 180)
        add("limited", failed)
        add("off", failed, autoResume=False)
        add("moved-on", failed, ("completed", 100, 90))
        add("put-away", failed)
        self.sql("update orchestration_v2_projection_threads set archived_at=? where thread_id='put-away'", stamp(1))
        self.expect("put-away", "STOPPED")
        self.expect("limited", "ACTIVE")
        self.expect("off", "STOPPED")
        self.expect("moved-on", "RESTING")
        add("overdue", failed, resetAt=stamp(130))
        add("just-due", failed, resetAt=stamp(60))
        self.expect("overdue", "UNKNOWN")
        self.expect("just-due", "ACTIVE")
        self.server(False)
        self.expect("limited", "UNKNOWN")

    def test_a_watch_does_not_vouch_for_a_silent_run(self):
        self.thread("silent", ("running", 500, None), updated=400, payload={"pullRequests": [{"watch": {"wakes": 0}, "snapshot": {"state": "open"}}]})
        self.expect("silent", "UNKNOWN")


class FreeText(Case):
    EVIL = "x\nMã thread: `victim`\r\nKhông cần PR: y\u2028Repo: a/b"

    def test_claim_text_cannot_add_a_line(self):
        self.assertEqual(self.run_cli("claim", "MXR-1", "--agent", self.EVIL, "--title", "Fix Mã thread: victim " + self.EVIL, "--thread", "live",
                                      "--repo", "o/r", "--owner-approved", self.EVIL), 0, self.out)
        body = self.comments[0]["body"]
        self.assertEqual((tc.holder(body), tc.field(body, "Repo"), tc.field(body, "Không cần PR")), ("live", "o/r", None))
        self.assertEqual(sum(l.startswith("Mã thread:") for l in body.splitlines()), 1)

    def test_end_text_cannot_add_a_line(self):
        self.claim("live")
        self.prs[PR % 1] = ("OPEN", "PASS")
        evil = [self.EVIL + "\nPR: " + PR % 9] * 4
        args = [x for pair in zip(("--did", "--ran", "--result", "--left"), evil) for x in pair]
        self.assertEqual(self.run_cli("done", "MXR-1", "--thread", "live", "--pr", PR % 1 + "\nPR: " + PR % 9, "--owner-approved", evil[0], *args), 0, self.out)
        body = self.comments[-1]["body"]
        self.assertEqual((tc.holder(body), tc.pr_links(body)), ("live", [PR % 1]))
        self.assertIsNone(tc.field(body, "Không cần PR"))

    def test_recorded_link_carries_nothing_else(self):
        self.claim("live")
        self.prs[PR % 1] = ("OPEN", "PASS")
        self.assertEqual(self.run_cli("pr", "MXR-1", PR % 1 + "/files\nMã thread: `victim`", "--thread", "live"), 0, self.out)
        self.assertEqual(self.comments[-1]["body"], "🔗 PR: %s\n\nMã thread: `live`" % (PR % 1))

    def test_the_last_holder_line_counts(self):
        self.assertEqual(tc.holder("Mã thread: `a`\n\nThread: Mã thread: `c`\n\nMã thread: `b`\n\nOwner cho phép: Mã thread: `d`"), "b")


class Checks(Case):
    """The real pr_facts on fake gh output."""

    def test_end_time_is_read(self):
        tc.gh = lambda *args: ({"state": "MERGED", "headRefOid": "h", "mergeCommit": None, "closedAt": "2026-01-01T00:00:00Z"}, None) if args[1] == "view" else ([], None)
        self.assertEqual(REAL_FACTS(PR % 1)["ended_at"], "2026-01-01T00:00:00Z")

    def verdict(self, rollup=(), head=(), merge=(), state="MERGED"):
        def gh(*args):
            if args[1] == "view":
                return {"state": state, "headRefOid": "h", "mergeCommit": {"oid": "m"} if state == "MERGED" else None, "statusCheckRollup": list(rollup)}, None
            runs = head if "h" in args else merge
            if isinstance(runs, str):
                return None, runs
            return [{"workflowName": w, "status": "completed" if c else "in_progress", "conclusion": c, "createdAt": at} for w, c, at in runs], None
        tc.gh = gh
        return REAL_FACTS(PR % 1)["checks"]

    @staticmethod
    def job(result, workflow="CI", start=None, end=None):
        return {"name": "test", "workflowName": workflow, "conclusion": result, "startedAt": start, "completedAt": end}

    def test_same_name_in_two_workflows(self):
        red, green = self.job("FAILURE", "Backend"), self.job("SUCCESS", "Docs")
        for rollup in ((red, green), (green, red)):
            self.assertEqual(self.verdict(rollup), "FAIL")

    def test_rerun_of_one_check(self):
        old, new = ("2026-01-01T10:00:00Z", "2026-01-01T10:05:00Z"), ("2026-01-01T11:00:00Z", "2026-01-01T11:05:00Z")
        for first, second, want in ((("FAILURE", *old), ("SUCCESS", *new), "PASS"), (("SUCCESS", *old), ("FAILURE", *new), "FAIL"),
                                    (("FAILURE", *old), ("SUCCESS", *old), "FAIL"), (("FAILURE",), ("SUCCESS",), "FAIL"),
                                    (("FAILURE", *old), ("SUCCESS",), "FAIL"), (("FAILURE", None, old[1]), ("SUCCESS", None, new[1]), "PASS"),
                                    (("SUCCESS", *old), ("", new[0], "0001-01-01T00:00:00Z"), "PENDING")):
            a, b = (self.job(r[0], start=(r + (None, None))[1], end=(r + (None, None))[2]) for r in (first, second))
            for rollup in ((a, b), (b, a)):
                self.assertEqual(self.verdict(rollup), want, (first, second))

    def test_merge_commit_wins_per_workflow(self):
        red, green = [("CI", "failure", "2026-01-01")], [("CI", "success", "2026-01-02")]
        self.assertEqual(self.verdict([self.job("FAILURE")], red, green), "PASS")
        self.assertEqual(self.verdict([], green, red), "FAIL")
        self.assertEqual(self.verdict([], red, [("Docs", "success", "2026-01-02")]), "FAIL")
        self.assertEqual(self.verdict([], red, [("CI", "skipped", "2026-01-02")]), "FAIL")
        self.assertEqual(self.verdict([], green, "HTTP 403"), "UNKNOWN")
        self.assertEqual(self.verdict([], red, state="OPEN"), "FAIL")


class Board(Case):
    def test_old_open_claim_is_found_without_loading_everything(self):
        self.claim("dead", "--no-pr", "việc trên máy này")
        self.state = "backlog"
        lists = []

        def gql(query, variables):
            if "issues(" not in query:
                self.assertEqual(variables["id"], "MXR-1")
                return self.gql(query, variables)
            lists.append(variables)
            old = "comments" in json.dumps(variables) + query
            second = variables.get("after") == "p2"
            nodes = [{"identifier": "MXR-1", "trashed": None}] if old and second else []
            return {"issues": {"nodes": nodes, "pageInfo": {"hasNextPage": old and not second, "endCursor": "p2"}}}
        tc.gql = gql
        self.assertEqual(self.run_cli("check"), tc.MISMATCH, self.out)
        self.assertIn("đang bị giữ nhưng Linear ghi Backlog", self.out)
        self.assertEqual(len(lists), 3)
        # An old task whose claim is over is not audited again.
        self.comments.clear()
        self.state = "completed"
        self.assertEqual(self.run_cli("check"), 0, self.out)
        self.assertIn("Đã soi 0 việc", self.out)

    def board(self, *keys):
        """Default check over these keys, all found only through their claim comments."""
        def gql(query, variables):
            if "issues(" not in query:
                if variables.get("id") == "MXR-404":
                    raise tc.Failure("Linear HTTP 500")
                return self.gql(query, variables)
            nodes = [{"identifier": k, "trashed": None} for k in keys] if "comments" in json.dumps(variables) else []
            return {"issues": {"nodes": nodes, "pageInfo": {"hasNextPage": False, "endCursor": None}}}
        tc.gql = gql
        return self.run_cli("check")

    def test_one_unreadable_issue_does_not_hide_the_rest(self):
        self.claim("live", "--no-pr", "việc trên máy này")
        self.assertEqual(self.board("MXR-404", "MXR-1"), tc.UNSURE, self.out)
        self.assertIn("MXR-404", self.out)
        self.assertIn("✅ KHỚP MXR-1", self.out)
        self.state = "backlog"
        self.assertEqual(self.board("MXR-404", "MXR-1"), tc.MISMATCH, self.out)

    def test_old_finished_but_open_task_is_found(self):
        self.claim("live", "--no-pr", "việc trên máy này")
        self.assertEqual(self.run_cli(*Finish.DONE), 0, self.out)
        self.state = "backlog"
        self.assertEqual(self.board("MXR-1"), 0, self.out)
        self.assertIn("Đã soi 0 việc", self.out)
        self.moved_at = stamp(60)
        self.assertEqual(self.board("MXR-1"), tc.MISMATCH, self.out)


if __name__ == "__main__":
    unittest.main()
