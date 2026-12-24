"""Two isolated Lua clients, sidecar file bridges and the real local relay.

Run python -B tools/test/practice_sharing_loopback.py with the existing
server Node dependencies and Lua 5.4 test runtime. No public network,
game process, real profile or system clipboard is involved.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import sys
import time

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / ".codex-work/re-python"))
from lupa.lua54 import LuaRuntime

node = r'''
const assert = require("node:assert/strict");
const http = require("node:http");
const path = require("node:path");
const { createApi } = require("./server/api");
const { createProfileClient } = require("./sidecar/profile");
const { createSetupSharing } = require("./sidecar/setup_sharing");
const logs = [], copies = [], posts = [], gets = [];
const log = line => logs.push(line);
const root = process.argv[1];
const api = createApi({ dataDir: path.join(root,"testdb"), log });
const server = http.createServer(async (req,res) => {
  if (req.url.startsWith("/api/setups/")) {
    if (req.method === "GET") {
      assert(!req.headers.authorization); gets.push(req.url.split("/").pop());
    } else {
      assert(req.headers.authorization); res.once("finish", () => posts.push(res.statusCode));
    }
  }
  assert(await api.handleHttp(req,res));
});
server.listen(0, "127.0.0.1", async () => {
  const relayUrl = "ws://127.0.0.1:" + server.address().port;
  const clients = [], bridges = [];
  for (const user of ["author","guest"]) {
    const ipcDir = path.join(root,user);
    const client = createProfileClient({ relayUrl, tokenFile: path.join(ipcDir,"token"), log });
    clients.push(client);
    const bridge = createSetupSharing({
      ipcDir, requestSetup: client.requestSetup, log,
      useStat: user === "guest", copy: code => { copies.push(code); return true; }
    });
    bridges.push(bridge);
    if (user === "author") {
      await client.handleProfileUpsert({prometheusId:"7".repeat(24),displayName:"Júlia / 雪 🌙"});
    }
  }
  process.stdin.once("data", () => {
    for (const b of bridges) b.shutdown();
    for (const c of clients) c.shutdown();
    server.close(() => {
      api.close();
      assert.deepEqual(posts,[201,200,201,200,201,200,201,200]);
      assert.deepEqual(copies,gets.slice(0,4));
      assert.equal(new Set(copies).size,4);
      assert.equal(gets.length,5);
      assert(!logs.some(line => line.includes("OSPlusPractice") ||
            gets.some(code => line.includes(code)) || clients.some(c => line.includes(c._token))));
      process.stdout.write("ok\n");
    });
  });
  process.stdout.write("ready\n");
});
'''

def client():
    lua = LuaRuntime()
    lua.execute('os.getenv = function() error("unexpected environment lookup") end')
    for module in ("practice_presets", "practice_setup_share"):
        src = (root / "mod/OSPlus/scripts" / (module + ".lua")).read_text(encoding="utf-8")
        lua.globals().package.loaded[module] = lua.execute(src)
    lua.execute('store = require("practice_presets"); share = require("practice_setup_share")')
    return lua

def exchange(lua, folder, verb, value, expected="ok"):
    op = lua.globals().share.begin(verb, value, folder)
    assert op and not isinstance(op, tuple), (verb, op)
    for _ in range(1300):
        result = lua.globals().share.poll(op)
        if result:
            assert result.status == expected, (verb, result.status, expected)
            return result
        time.sleep(0.01)
    raise AssertionError("No reply")

with TemporaryDirectory(prefix="osplus-loopback ") as tmp:
    proc = subprocess.Popen(["node", "-e", node, tmp], cwd=root, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    try:
        ready = proc.stdout.readline()
        assert ready.strip() == b"ready"
        a, g = client(), client()
        author = (Path(tmp) / "author/PartyPractice").as_posix()
        guest = (Path(tmp) / "guest/PartyPractice").as_posix()
        make = a.eval('''function(v)
            local p = {x=1e-8, y=1.23456, z=-3.45}
            local data = {name="Drill • Defesa "..v,map="GTD_AhtenCity",creator="Spoofed",bots={}}
            for i=1, v==4 and 6 or 1 do
                local b = {characterId="CD_Kai",team=2,level=3,point=p,yaw=0,name="練習"}
                data.bots[i] = b
                if v>=2 then
                    b.awakenings={"TD_X", "TD_Y"}
                    b.settings={ai=2,aiReactionMs=250,actionSlot=0,target=0,trigger=4,
                        triggerSlot=3,delay=0,reactionMs=0,exitLeadMs=25,steps={}}
                end
                if v>=3 then
                    data.core={speed=1300,x=12,y=31,aimX=400,aimY=0}
                    b.settings.steps={
                        {kind="move",point=p,overlap=true},
                        {kind="action",action_slot=1,target_kind="core"},
                        {kind="wait",seconds=.3},
                        {kind="move",point=p,overlap=false},
                    }
                end
                if v==4 then
                    for j=5,1024 do
                        b.settings.steps[j]={kind="action",action_slot=1,target_kind="point",
                            point={x=-1.1234567891234567,y=2.345678912345678,z=3.1234567891234567}}
                    end
                end
            end
            return data
        end''')
        for version in (1,2,3,4):
            snapshot = make(version)
            wire = a.globals().store.portable(snapshot)
            assert isinstance(wire,str) and wire.startswith(f"OSPlusPractice\t{min(version,3)}\n")
            assert "Spoofed" not in wire
            upload = exchange(a,author,"share",snapshot)
            assert upload.creator == "Júlia / 雪 🌙"
            assert exchange(a,author,"share",snapshot).code == upload.code
            assert exchange(a,author,"copy",upload.code).code == upload.code
            preview = exchange(g,guest,"get","  " + upload.code.lower().replace("-","") + "  ")
            assert preview.code == upload.code and preview.creator == upload.creator == preview.layout.creator
            assert g.globals().store.portable(preview.layout) == wire
            assert not list(Path(guest).glob("Import*"))
            catalog_id = g.globals().store.create(preview.layout,guest)
            assert type(catalog_id) is int
            local_copy, err, _ = g.globals().store.read(catalog_id,guest)
            assert err is None and local_copy.creator == upload.creator
            assert g.globals().store.portable(local_copy) == wire
            print(f"PASS: Lua v{min(version,3)}, {len(wire.encode())} bytes, authenticated share + duplicate, stub copy, anonymous preview, save, reopen")
        exchange(g,guest,"get","OS-2222-AAAA","missing")
        exchange(g,guest,"share",preview.layout,"identity")
        proc.stdin.write(b"stop\n")
        proc.stdin.close()
        exit_code = proc.wait(timeout=5)
        assert exit_code == 0 and proc.stdout.readline().strip() == b"ok"
        print("PASS: missing code, unpaired share rejected, copied codes, attribution, no disclosure in test logs")
    finally:
        if proc.poll() is None:
            proc.terminate()
            proc.wait()
