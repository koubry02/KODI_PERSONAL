// Who the safe opens for, and who not:  node phone/test/safe.mjs
import { readFileSync, writeFileSync } from "node:fs";
const code = readFileSync(new URL("../safe/worker.js", import.meta.url), "utf8").replace(/import \{ DurableObject \}.*\n/, "class DurableObject {}\n") + "\nexport { who };\n";
writeFileSync("/tmp/lune_safe.mjs", code);
const { who } = await import("/tmp/lune_safe.mjs");
const make = () => crypto.subtle.generateKey({ name: "RSASSA-PKCS1-v1_5", modulusLength: 2048, publicExponent: new Uint8Array([1, 0, 1]), hash: "SHA-256" }, true, ["sign", "verify"]);
const github = await make(), other = await make();
const keys = async () => [{ ...(await crypto.subtle.exportKey("jwk", github.publicKey)), kid: "k1" }];
const b64 = (x) => Buffer.from(x).toString("base64url"), now = Math.floor(Date.now() / 1000);
const fine = { iss: "https://token.actions.githubusercontent.com", aud: "lune-safe", exp: now + 300, nbf: now - 5, repository_id: "1476067497", repository_owner_id: "66688891",
  ref: "refs/heads/main", event_name: "push", workflow_ref: "koubry02/KODI_PERSONAL/.github/workflows/lune.yml@refs/heads/main", job_workflow_ref: "koubry02/KODI_PERSONAL/.github/workflows/lune.yml@refs/heads/main" };
const note = async (says, by = github, head = { alg: "RS256", kid: "k1" }) => {
  const text = b64(JSON.stringify(head)) + "." + b64(JSON.stringify({ ...fine, ...says }));
  return text + "." + b64(new Uint8Array(await crypto.subtle.sign("RSASSA-PKCS1-v1_5", by.privateKey, new TextEncoder().encode(text))));
};
let bad = 0;
const check = async (name, n, want) => { const got = await who(n, keys); const ok = want ? got !== "" : got === ""; bad += !ok; console.log(ok ? "ok   " : "WRONG", name, got && `(${got})`); };
await check("our build", await note({}), false);
await check("started by hand", await note({ event_name: "workflow_dispatch" }), false);
await check("after a rename", await note({ workflow_ref: "koubry02/Lune/.github/workflows/lune.yml@refs/heads/main", job_workflow_ref: "koubry02/Lune/.github/workflows/lune.yml@refs/heads/main" }), false);
for (const [name, says] of Object.entries({ "another repo": { repository_id: "1" }, "a new repo with the old name": { repository_id: "99", repository_owner_id: "66688891" }, "another owner": { repository_owner_id: "2" }, "another branch": { ref: "refs/heads/x" },
  "a pull request": { event_name: "pull_request" }, "a pull request, the other kind": { event_name: "pull_request_target" }, "another build": { workflow_ref: "koubry02/KODI_PERSONAL/.github/workflows/check-updates.yml@refs/heads/main" }, "a build called from elsewhere": { job_workflow_ref: "x/y/.github/workflows/z.yml@refs/heads/main" },
  "for another place": { aud: "sts.amazonaws.com" }, "another issuer": { iss: "https://evil.test" }, "yesterday's": { exp: now - 1 }, "tomorrow's": { nbf: now + 900 }, "without an end": { exp: undefined } })) await check("refused: " + name, await note(says), true);
await check("refused: signed by somebody else", await note({}, other), true);
await check("refused: no signature", (await note({}, github, { alg: "none", kid: "k1" })).replace(/\.[^.]*$/, "."), true);
const real = await note({}), parts = real.split(".");
await check("refused: changed after signing", [parts[0], b64(JSON.stringify({ ...fine, x: 1 })), parts[2]].join("."), true);
for (const x of ["", "a.b.c", "nonsense", null]) await check("refused: " + JSON.stringify(x), x, true);
process.exit(bad ? 1 : 0);
