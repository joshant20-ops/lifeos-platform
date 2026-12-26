import importlib.util
import json
import os
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"engineer"))
spec=importlib.util.spec_from_file_location("managed_predbat",ROOT/"scripts/lifeos-managed-update-runner.py")
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

class Native(unittest.TestCase):
    def host(self,old="v10.0.3",new="v10.1.0",auto="off",option=None):
        h=Mock()
        h._get.side_effect=[
            {"entity_id":"update.predbat_version","state":"on" if old!=new else "off",
             "attributes":{"installed_version":old,"latest_version":new,"in_progress":False}},
            {"entity_id":"switch.predbat_auto_update","state":auto},
            {"entity_id":"select.predbat_update","attributes":{"options":option or [new+" release"]}}
        ]
        return h
    def test_native_detection(self):
        self.assertEqual(m.versions(self.host()),("v10.0.3","v10.1.0","v10.1.0 release"))
    def test_no_update(self):
        self.assertEqual(m.versions(self.host(new="v10.0.3")),("v10.0.3","v10.0.3",None))
    def test_native_auto_and_beta_and_ambiguous_are_rejected(self):
        for h in (self.host(auto="on"),self.host(option=["v10.1.0 x (beta)"]),
                  self.host(option=["v10.1.0 a","v10.1.0 b"]),self.host(new="v10.1.0-beta")):
            with self.assertRaises(ValueError):m.versions(h)
    def test_risk_escalates_minor_and_changed_enphase(self):
        policy={"risk_terms":["breaking"]}
        old={"version":"v10.1.0","files":{"enphase.py":"a"}}
        new={"version":"v10.1.1","files":{"enphase.py":"a"},"release_notes":"fix"}
        self.assertEqual(m.disposition(policy,old,new),"routine")
        for change in ({"version":"v10.2.0"},{"files":{"enphase.py":"b"}},{"release_notes":"breaking change"}):
            self.assertEqual(m.disposition(policy,old,{**new,**change}),"review")
    def test_no_fabricated_gate(self):
        h=Mock();h.healthy.return_value=True;h.predbat_ready.return_value=False
        h.predbat_status.return_value="Demand"
        self.assertFalse(m.gate(h))
        h.predbat_ready.return_value=True;h.predbat_status.return_value="Charging"
        self.assertFalse(m.gate(h))
        h.predbat_status.return_value="Demand"
        self.assertTrue(m.gate(h))
    def test_final_telemetry_flicker_waits(self):
        clock=[0]
        with patch.object(m,"gate",side_effect=[True,False,True,True]),patch.object(m.time,"monotonic",side_effect=lambda:clock[0]),patch.object(m.time,"sleep",side_effect=lambda n:clock.__setitem__(0,clock[0]+n)):
            refresh=Mock()
            m.wait_gate(Mock(),refresh,seconds=120)
            self.assertEqual(clock[0],60)
            self.assertEqual(refresh.call_count,2)
    def test_failed_gate_times_out_no_post(self):
        clock=[0]
        with patch.object(m,"gate",return_value=False),patch.object(m.time,"monotonic",side_effect=lambda:clock[0]),patch.object(m.time,"sleep",side_effect=lambda n:clock.__setitem__(0,clock[0]+n)),patch.object(m,"native_request") as req:
            with self.assertRaisesRegex(ValueError,"Natural battery"):
                m.wait_gate(Mock(),seconds=120)
            req.assert_not_called()
    def test_revalidation_failure_is_not_retried(self):
        with patch.object(m,"gate",return_value=True),patch.object(m.time,"sleep") as sleep:
            with self.assertRaisesRegex(ValueError,"identity changed"):
                m.wait_gate(Mock(),Mock(side_effect=ValueError("identity changed")))
            sleep.assert_not_called()

class Backup(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)/"config";self.root.mkdir()
        self.state=Path(self.temp.name)/"state";self.state.mkdir()
        for n in ("predbat.py","enphase.py","apps.yaml","manifest.yaml","secrets.yaml"):
            (self.root/n).write_text(n)
        self.old={"files":{n:m.blob((self.root/n).read_bytes()) for n in ("predbat.py","enphase.py")},"version":"v1.2.3"}
        self.new={**self.old,"version":"v1.2.4"}
        self.config=m.config_hashes(self.root,self.old)
        self.sid="a"*64
    def fake(self,*args):
        if args[0]=="backup":
            self.assertEqual(args[-1],str(self.root))
            return json.dumps({"message_type":"summary","snapshot_id":self.sid[:8]}).encode()
        if args[0]=="snapshots":
            return json.dumps([{"id":self.sid,"paths":[str(self.root)],"tags":["lifeos-predbat-update"]}]).encode()
        if args[0]=="restore":
            dest=Path(args[args.index("--target")+1])/str(self.root).lstrip("/")
            shutil.copytree(self.root,dest)
            self.assertIn("--verify",args)
            return b""
        self.fail("Unexpected restic call "+args[0])
    def test_scoped_backup_verified_restore_no_forget(self):
        with patch.object(m,"STATE",self.state),patch.object(m.subprocess,"run",return_value=Mock(returncode=0)),patch.object(m,"restic",side_effect=self.fake) as restic:
            self.assertEqual(m.backup(self.root,self.old,self.config),self.sid)
            self.assertEqual([c.args[0] for c in restic.call_args_list],["backup","snapshots","restore"])
            self.assertEqual(list(self.state.iterdir()),[])
    def test_lock_fails_closed_no_unlock_or_forget(self):
        with patch.object(m.subprocess,"run",return_value=Mock(returncode=11)) as cmd:
            with self.assertRaisesRegex(ValueError,"lock contention"):
                m.restic("backup","/synthetic")
            self.assertEqual(cmd.call_args.args[0][1:4],["--retry-lock","5m","backup"])
    def test_unknown_app_drift_collision_and_patch(self):
        self.assertEqual(m.baseline(self.root,self.old,self.new,{}),self.config)
        (self.root/"predbat.py").write_text("changed")
        with self.assertRaisesRegex(ValueError,"Unknown live"):
            m.baseline(self.root,self.old,self.new,{})
    def test_wrong_snapshot_scope(self):
        def wrong(*args):
            if args[0]=="snapshots":return json.dumps([{"id":self.sid,"paths":["/wrong"],"tags":["lifeos-predbat-update"]}]).encode()
            return self.fake(*args)
        with patch.object(m,"STATE",self.state),patch.object(m.subprocess,"run",return_value=Mock(returncode=0)),patch.object(m,"restic",side_effect=wrong):
            with self.assertRaisesRegex(ValueError,"Wrong snapshot scope"):
                m.backup(self.root,self.old,self.config)
    def test_restored_config_drift(self):
        def wrong(*args):
            out=self.fake(*args)
            if args[0]=="restore":
                dest=Path(args[args.index("--target")+1])/str(self.root).lstrip("/")
                (dest/"apps.yaml").write_text("different")
            return out
        with patch.object(m,"STATE",self.state),patch.object(m.subprocess,"run",return_value=Mock(returncode=0)),patch.object(m,"restic",side_effect=wrong):
            with self.assertRaisesRegex(ValueError,"Configuration changed"):
                m.backup(self.root,self.old,self.config)
    def test_real_fixture_sqlite_restore_integrity(self):
        with sqlite3.connect(self.root/"history.db") as db:
            db.execute("CREATE TABLE t(x)");db.execute("INSERT INTO t VALUES (1)")
        with patch.object(m,"STATE",self.state),patch.object(m.subprocess,"run",return_value=Mock(returncode=0)),patch.object(m,"restic",side_effect=self.fake):
            self.assertEqual(m.backup(self.root,self.old,self.config),self.sid)

    def test_corrupt_restored_database_blocks(self):
        (self.root/"history.db").write_bytes(b"SQLite format 3\0"+b"corrupt")
        with patch.object(m,"STATE",self.state),patch.object(m.subprocess,"run",return_value=Mock(returncode=0)),patch.object(m,"restic",side_effect=self.fake):
            with self.assertRaises(sqlite3.DatabaseError):
                m.backup(self.root,self.old,self.config)

class Lifecycle(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        base=Path(self.tmp.name); self.journal=base/"attempt.json"
        for name,value in [("JOURNAL",self.journal),("PREVIOUS",base/"old-attempt"),("INSTALL",base),("STATE",base)]:
            p=patch.object(m,name,value);p.start();self.addCleanup(p.stop)
        self.host=Mock()
        self.mocks={}
        for name,value in [("host_context",(self.host,"fixture")),("versions",("v10.0.3","v10.1.0","v10.1.0 release")),
                           ("docker_identity",("cid","start")),("release",{"version":"v10.1.0","commit":"a"*40,"files":{"enphase.py":"a"}}),
                           ("baseline",{}),("disposition","review"),("wait_gate",None),("wait_sanity",None),("sanity_pass",True),
                           ("backup","a"*64),("native_request",None)]:
            p=patch.object(m,name,return_value=value);self.mocks[name]=p.start();self.addCleanup(p.stop)
    def test_schedule_observes_without_opt_in(self):
        m.run("auto",{})
        self.mocks["backup"].assert_not_called()
        self.mocks["native_request"].assert_not_called()
    def test_prepare_restore_no_post(self):
        m.run("prepare",{})
        self.mocks["backup"].assert_called_once()
        self.mocks["native_request"].assert_not_called()
        self.assertFalse(self.journal.exists())
    def test_existing_journal_never_replays(self):
        self.journal.write_text("{}");self.journal.chmod(0o600)
        with patch.object(m,"root_file"):
            with self.assertRaisesRegex(ValueError,"Unresolved"):
                m.run("auto",{})
        self.mocks["native_request"].assert_not_called()
    def test_backup_error_no_post(self):
        self.mocks["backup"].side_effect=ValueError("lock contention")
        with self.assertRaisesRegex(ValueError,"lock contention"):
            m.run("prepare",{})
        self.mocks["native_request"].assert_not_called()

    def test_apply_persists_before_single_native_request(self):
        self.host._get.return_value={"attributes":{"installed_version":"v10.1.0"}}
        def dispatched(token,option):
            receipt=json.loads(self.journal.read_text())
            self.assertEqual(receipt["version"],"v10.1.0")
            self.assertEqual(receipt["snapshot"],"a"*64)
            self.assertEqual(option,"v10.1.0 release")
        self.mocks["native_request"].side_effect=dispatched
        with patch.object(m.sys.stdin,"isatty",return_value=True),patch("builtins.input",return_value="UPDATE PREDBAT v10.1.0"),patch.object(m,"check_target"),patch.object(m,"accept_local") as accept:
            m.run("apply",{})
            accept.assert_called_once()
        self.mocks["native_request"].assert_called_once()
        self.assertTrue(self.journal.exists())
    def test_request_failure_retains_journal(self):
        self.mocks["native_request"].side_effect=ValueError("unconfirmed")
        with patch.object(m.sys.stdin,"isatty",return_value=True),patch("builtins.input",return_value="UPDATE PREDBAT v10.1.0"):
            with self.assertRaisesRegex(ValueError,"unconfirmed"):m.run("apply",{})
        self.assertTrue(self.journal.exists())
        with patch.object(m,"root_file"):
            with self.assertRaisesRegex(ValueError,"Unresolved"):m.run("auto",{})
        self.mocks["native_request"].assert_called_once()

if __name__=="__main__":unittest.main()
