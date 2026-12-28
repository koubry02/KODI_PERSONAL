// What a notification says. The Android app says the same (News.java).
const p2 = (n) => String(n).padStart(2, "0");
/** {title, body} of a note from the TV (resources/lib/news.py). */
export function words(n) {
  if (n.hello) return { title: "Lune", body: "Notifications are on" };
  const what = n.n > 1 ? (n.e === 1 ? `Season ${n.s} is out` : `${n.n} new episodes are out`) : `${n.s}x${p2(n.e)} is out${n.et && !/^(episode|tba|tbd)\b/i.test(n.et) ? ": " + n.et : ""}`;
  return { title: n.t, body: what };
}
