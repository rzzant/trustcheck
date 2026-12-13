import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Scam Awareness & Safety Guide",
  description:
    "Practical safety rules for protecting yourself and your family against UPI, KYC, digital arrest, and job scams in India.",
};

const GUIDES = [
  {
    title: "UPI PIN & QR Codes: Receive vs. Pay",
    rule: "You NEVER need to enter your UPI PIN or scan a QR code to receive money.",
    detail:
      "Scammers send a 'collect' request disguised as a cashback, OLX advance, or refund. Entering your PIN or scanning their QR deducts money from your bank account.",
  },
  {
    title: "Digital Arrest & Fake Police / CBI / TRAI Calls",
    rule: "Indian law enforcement and TRAI never conduct 'digital arrests' over video calls.",
    detail:
      "If someone claims your Aadhaar or mobile number was used in a crime and tells you not to hang up or tell your family, disconnect immediately and dial 1930.",
  },
  {
    title: "Fake KYC & Electricity Disconnection Messages",
    rule: "Banks and electricity boards never ask you to update KYC via shortened SMS links or personal mobile numbers.",
    detail:
      "Always open your official banking app directly or call the helpline number printed on the back of your debit/credit card.",
  },
  {
    title: "Fake Jobs, Internships & Task Scams",
    rule: "Legitimate employers never ask candidates for registration, laptop, or refundable security fees.",
    detail:
      "Beware of Telegram/WhatsApp 'like videos and earn daily' schemes that ask for prepaid deposits to unlock higher commissions.",
  },
  {
    title: "APK Files & Remote Screen Sharing",
    rule: "Never install .apk files from WhatsApp/SMS or install AnyDesk/TeamViewer for 'customer support'.",
    detail:
      "Remote-access apps give scammers live control over your screen, banking apps, and incoming SMS OTPs.",
  },
];

export default function ResourcesPage() {
  return (
    <div className="mx-auto max-w-4xl px-4 py-12 sm:px-6">
      <p className="text-xs font-semibold uppercase tracking-wider text-teal-700">
        Safety Resources
      </p>
      <h1 className="mt-2 text-3xl font-semibold tracking-tight text-zinc-950">
        Recognize common Indian scam playbooks
      </h1>
      <p className="mt-3 text-sm leading-relaxed text-zinc-600 sm:text-base">
        Share these five rules with parents and family members—most financial
        frauds rely on urgency and one of these predictable steps.
      </p>

      <div className="mt-10 space-y-4">
        {GUIDES.map((g) => (
          <article
            key={g.title}
            className="rounded-2xl border border-zinc-200 bg-white p-6"
          >
            <h2 className="text-base font-semibold text-zinc-950">{g.title}</h2>
            <p className="mt-2 rounded-lg border border-zinc-200 bg-zinc-50 px-3.5 py-2 text-xs font-semibold text-zinc-900">
              Golden Rule: {g.rule}
            </p>
            <p className="mt-3 text-sm leading-relaxed text-zinc-600">
              {g.detail}
            </p>
          </article>
        ))}
      </div>

      <div className="mt-10 rounded-2xl border border-red-200 bg-red-50/50 p-6">
        <h2 className="text-sm font-semibold text-red-950">
          Already shared an OTP or lost money?
        </h2>
        <p className="mt-2 text-xs leading-relaxed text-red-900">
          Time matters most in the first hour (the golden hour for freezing
          fraudulent transfers):
        </p>
        <ul className="mt-2 list-disc space-y-1 pl-5 text-xs text-red-900">
          <li>
            Call the National Cyber Crime Helpline at <strong>1930</strong>{" "}
            immediately.
          </li>
          <li>
            File a complaint at{" "}
            <a
              href="https://cybercrime.gov.in"
              target="_blank"
              rel="noreferrer"
              className="font-semibold underline"
            >
              cybercrime.gov.in
            </a>
            .
          </li>
          <li>
            Notify your bank&apos;s official fraud desk to freeze compromised
            accounts or UPI IDs.
          </li>
        </ul>
      </div>
    </div>
  );
}
