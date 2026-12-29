import type { Ref } from "react";
import type { Lang } from "@/lib/easy";

const TEXT = {
  en: { button: "Watch how it works (2:36)", title: "How it works, in 2 minutes 36 seconds", about: "What the site can do and how to use it. The narration and captions are in Bangla." },
  bn: { button: "ভিডিওতে দেখুন (২:৩৬)", title: "কীভাবে ব্যবহার করবেন, ২ মিনিট ৩৬ সেকেন্ডে", about: "এখানে কী কী বিশ্লেষণ আছে আর কীভাবে করবেন, পুরোটা এই ভিডিওতে।" },
};

/** Scrolls to the overview video and starts it. */
export function TourButton({ lang, video }: { lang: Lang; video: { current: HTMLVideoElement | null } }) {
  return <button lang={lang} onClick={() => { const v = video.current; v?.scrollIntoView({ behavior: "smooth", block: "center" }); v?.play().catch(() => {}); }}><span aria-hidden="true">▶ </span>{TEXT[lang].button}</button>;
}

/** The overview video. Nothing of it but the still picture is loaded until someone plays it. */
export default function Tour({ lang, ref }: { lang: Lang; ref: Ref<HTMLVideoElement> }) {
  return (
    <section className="panel tour" lang={lang}>
      <div><h2>{TEXT[lang].title}</h2><p className="muted">{TEXT[lang].about}</p></div>
      <video ref={ref} controls playsInline preload="none" width={900} height={900} poster="/video/pvalio-overview.jpg" src="/video/pvalio-overview.mp4" aria-label={TEXT[lang].title} />
    </section>
  );
}
