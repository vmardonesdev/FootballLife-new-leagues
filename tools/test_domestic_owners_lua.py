"""Run the ownership parser and actual loader init under LuaJIT with mock DLL exports."""

from pathlib import Path
import tempfile
import unittest

import fl26world as W

try:
    from lupa import luajit21
except ImportError:
    luajit21 = None

LOADER = Path(__file__).resolve().parents[1] / "sider" / "experimental" / "fl26swiss.lua"
CLAIMS = {510: {"cid": 301, "suppress_stock": False}, 68: {"cid": 56, "suppress_stock": True}}

MOCK = """
CALLS, PAYLOAD, PROCS = {}, {}, {}
function log() end
function PROCS.fl26_swiss_install()
  CALLS[#CALLS + 1] = "install"
  return 9
end
function PROCS.fl26_swiss_log() return 0 end
function PROCS.fl26_swiss_stats() end
function PROCS.fl26_swiss_domestic_owners(v, n)
  CALLS[#CALLS + 1] = "declare"
  for i = 0, n - 1 do PAYLOAD[i + 1] = v[i] end
  return ACCEPTED
end
function PROCS.fl26_swiss_domestic_cups(v, n)
  assert(n >= 9)
  CALLS[#CALLS + 1] = "cup"
  return 1
end
function PROCS.fl26_swiss_domestic_door() return 1 end
function PROCS.fl26_join_domestic_guard(callback)
  CALLS[#CALLS + 1] = callback == nil and "probe" or "arm"
  return DOOR_READY
end
ffi = {
  cdef = function() end,
  cast = function(_, x) return x end,
  new = function() return {} end,
  C = {
    fl26swiss_MultiByteToWideChar = function() return 0 end,
    LoadLibraryA = function() CALLS[#CALLS + 1] = "load"; return true end,
    GetProcAddress = function(_, name) return PROCS[name] end,
    GetModuleHandleA = function(name) if name == "fl26join.dll" then return JOIN_DLL end; return 0 end
  }
}
"""


@unittest.skipUnless(luajit21, "requires Lupa with LuaJIT 2.1")
class DomesticOwnerLoader(unittest.TestCase):
    def init_world(self, *, owners=None, lines=(), accepted=2, abi=True, join=True, door=True,
                   guard_abi=True, repeat=1, cups=True):
        lua = luajit21.LuaRuntime()
        lua.execute(MOCK)
        g = lua.globals()
        g.ACCEPTED = accepted
        g.JOIN_DLL = "join" if join else None
        g.DOOR_READY = int(door)
        if not abi:
            g.PROCS.fl26_swiss_domestic_owners = None
        if not guard_abi:
            g.PROCS.fl26_join_domestic_guard = None
        if not cups:
            g.PROCS.fl26_swiss_domestic_cups = None
        module = lua.execute(LOADER.read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory(prefix="domestic-owner-") as root:
            modules = Path(root) / "modules"
            modules.mkdir()
            domestic_cups = []
            if cups:
                for reg, owner in sorted((owners or {}).items()):
                    cid = owner["cid"]
                    domestic_cups.append("domestic_cup data=" + ",".join(map(str, [
                        1, cid, reg, 29, 67, 1, 1, 1, 67, 4, 1,
                        95, 0, 80, 25, 1, cid, reg, 2026, 4,
                        11, 12, 13, 14, 2, 1, 4, 2, 3, 1, 5, 6,
                    ])))
            W.write_world(modules / "fl26world.txt", "Fixture", [], groups=lines, domestic_owners=owners,
                          domestic_cups=domestic_cups)
            call = lua.eval("function(init, root) local ok, e = pcall(init, {sider_dir=root}); return ok, e end")
            for _ in range(repeat):
                ok, error = call(module.init, root)
        return ok, error, [g.CALLS[i] for i in range(1, len(g.CALLS) + 1)], [
            g.PAYLOAD[i] for i in range(1, len(g.PAYLOAD) + 1)]

    def test_serialized_world_declares_cups_and_arms_only_stock_replacement(self):
        ok, error, calls, words = self.init_world(owners=CLAIMS, lines=["uefa 68 0 3 67"])
        self.assertTrue(ok, error)
        self.assertEqual(calls, ["load", "declare", "cup", "cup", "probe", "arm", "install"])
        self.assertEqual(words, [1, 2, 56, 68, 1, 301, 510, 0])

    def test_legacy_does_not_require_new_export(self):
        ok, _, calls, _ = self.init_world(abi=False, lines=["league 67 cup=68"])
        self.assertTrue(ok)
        self.assertEqual(calls, ["load", "install"])

    def test_missing_abi_or_native_rejection_fails_before_install(self):
        for abi, accepted, expected in ((False, 2, "matching ownership ABI"),
                                         (True, -1, "native registry rejected"),
                                         (True, 1, "native registry rejected")):
            with self.subTest(abi=abi, accepted=accepted):
                ok, error, calls, _ = self.init_world(owners=CLAIMS, abi=abi, accepted=accepted)
                self.assertFalse(ok)
                self.assertIn(expected, error)
                self.assertNotIn("install", calls)

    def test_missing_contract_and_join_requirements_fail_before_install(self):
        for settings, expected, calls in (
            ({"cups": False}, "matching execution ABI", ["load", "declare"]),
            ({"join": False}, "matching stock fixture door", ["load", "declare", "cup", "cup", "probe"]),
            ({"guard_abi": False}, "matching stock fixture door", ["load", "declare", "cup", "cup", "probe"]),
        ):
            with self.subTest(settings=settings):
                ok, error, seen, _ = self.init_world(owners=CLAIMS, **settings)
                self.assertFalse(ok)
                self.assertIn(expected, error)
                self.assertEqual(seen, calls)
        ok, error, seen, _ = self.init_world(owners={510: CLAIMS[510]}, join=False, accepted=1)
        self.assertTrue(ok, error)
        self.assertEqual(seen, ["load", "declare", "cup", "install"])

    def test_invalid_duplicate_or_conflicting_ownership_fails_before_load(self):
        malformed = (
            "domestic_owner",
            "domestic_owner 2 1 56:68:1",
            "domestic_owner 1 2 56:68:1",
            "domestic_owner 1 1 56:68:2",
            "domestic_owner 1 1 56:1024:1",
            "domestic_owner 1 2 56:68:1,301:68:0",
            "domestic_owner 1 2 56:68:1,56:510:0",
            "domestic_owner 1 2 56:68:1,,301:510:0",
        )
        conflicts = (
            "domestic_owner 1 1 56:68:1",
            "ccup 301 ko=510 groups=0 entry=67:1",
            "ccup 511 ko=512 groups=0 cid=301 entry=67:1",
            "qround 10 3 510",
            "dates 68 like=122",
            "gsuper 510 league=67 cup=68",
        )
        for owners, lines in ([(None, [line]) for line in malformed] +
                              [(CLAIMS, [line]) for line in conflicts]):
            with self.subTest(lines=lines):
                ok, error, calls, _ = self.init_world(owners=owners, lines=lines)
                self.assertFalse(ok)
                self.assertIn("Domestic cups:", error)
                self.assertEqual(calls, [])

    def test_writer_rejects_incomplete_or_duplicate_claims(self):
        for owners in ({68: {"cid": 56}},
                       {68: {"cid": 56, "suppress_stock": True}, 510: {"cid": 56, "suppress_stock": False}}):
            with self.assertRaisesRegex(ValueError, "Invalid"):
                W.domestic_owner_line(owners)


if __name__ == "__main__":
    unittest.main()
