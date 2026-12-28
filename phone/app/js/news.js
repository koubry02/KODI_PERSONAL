// "A new episode is out", as a notification. The TV writes them, sealed, and the
// relay passes each one on at its hour, through Apple or Google; or the Android
// app keeps them and says them itself. What they say is only put together here.
import { seal, open, unb64 } from "./seal.js";
import { native } from "./ui.js";

export const can = () => !!native?.askNews || ("serviceWorker" in navigator && "PushManager" in window && "Notification" in window);
export const refused = () => (native?.askNews ? native.newsState() === "no" : "Notification" in window && Notification.permission === "denied");
export async function on() {
  if (native?.askNews) return native.newsState() === "on";
  if (!can() || Notification.permission !== "granted") return false;
  const reg = await navigator.serviceWorker.getRegistration();
  return !!(await reg?.pushManager.getSubscription());
}

/** Turn them on, from a tap: the phone asks its owner. "" when it worked, or why not. */
export async function start(line, voice) {
  if (native?.askNews) { native.askNews(); return ""; }
  if ((await Notification.requestPermission()) !== "granted") return "refused";
  const reg = await navigator.serviceWorker.ready;
  if (!voice) return "offline";
  let sub = await reg.pushManager.getSubscription();
  const ours = sub?.options?.applicationServerKey && String(new Uint8Array(sub.options.applicationServerKey)) === String(unb64(voice));
  if (sub && !ours) { await sub.unsubscribe(); sub = null; }
  sub ||= await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: unb64(voice) });
  await tell(line, sub, true);
  return "";
}
async function tell(line, sub, hello) {
  const { endpoint, keys } = sub.toJSON();
  line.plain({ push: { to: endpoint, p: keys.p256dh, a: keys.auth, ...(hello ? { m: await seal(line.link.keys, "news", Date.now(), { hello: 1 }) } : {}) } });
}
/** Apple changes the address now and then: say it again on each visit. */
export async function again(line) {
  if (native || !can() || Notification.permission !== "granted") return;
  const sub = await (await navigator.serviceWorker.getRegistration())?.pushManager.getSubscription();
  if (sub) await tell(line, sub);
}
export async function stop(line) {
  if (native?.stopNews) return native.stopNews();
  line?.plain({ push: 0 });
  const sub = await (await navigator.serviceWorker?.getRegistration())?.pushManager?.getSubscription();
  await sub?.unsubscribe();
}
/** What is coming up, as the relay has it: [{at, ...}], soonest first. */
export async function coming(keys, list) {
  const got = await Promise.all(list.map(([, m]) => open(keys, "news", m)));
  return got.filter(Boolean).map((g) => g.what);
}
