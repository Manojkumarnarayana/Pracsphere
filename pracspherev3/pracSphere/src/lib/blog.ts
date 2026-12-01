/**
 * Blog content.
 *
 * Posts are authored here as structured content so the blog works without a
 * CMS. Each `body` block is a heading, paragraph or list; the article page
 * renders them with semantic HTML. Replace or extend as real articles are
 * written. Dates are ISO strings.
 */
export type BlogBlock =
  | { type: "h2"; text: string }
  | { type: "h3"; text: string }
  | { type: "p"; text: string }
  | { type: "ul"; items: string[] };

export type BlogPost = {
  slug: string;
  title: string;
  excerpt: string;
  category: string;
  date: string;
  readingMinutes: number;
  author: { name: string; role: string };
  body: BlogBlock[];
};

export const blogPosts: BlogPost[] = [
  {
    slug: "why-service-firms-outgrow-spreadsheets",
    title: "Why professional service firms outgrow spreadsheets",
    excerpt:
      "Spreadsheets get a firm to its first few hundred clients. Here is where they stop working, and what to look for in the system that replaces them.",
    category: "Operations",
    date: "2026-08-01",
    readingMinutes: 6,
    author: { name: "Pracsphere team", role: "Product" },
    body: [
      {
        type: "p",
        text: "Almost every accounting, compliance or consulting firm starts with a spreadsheet. A client list. A compliance calendar. A sheet of who is doing what this month. It works because the firm is small enough that one person holds the whole picture in their head and the spreadsheet is just a reminder.",
      },
      { type: "h2", text: "The moment it stops working" },
      {
        type: "p",
        text: "The failure is rarely dramatic. It shows up as a filing that was on the sheet but not on anyone's list, a document a client sent to one partner that another partner asks for again, and a month-end where nobody is sure which invoices were raised. Each incident is small. Together they are the reason the firm feels busier than it is growing.",
      },
      {
        type: "ul",
        items: [
          "The client list and the work list drift apart because they are maintained by different people.",
          "Status lives in WhatsApp threads that are impossible to search three months later.",
          "Attendance, tasks and billing are in three tools that never agree with each other.",
          "New staff cannot be productive until they learn where everything is.",
        ],
      },
      { type: "h2", text: "What the replacement needs to do" },
      {
        type: "p",
        text: "The instinct is to buy a CRM. A CRM fixes the client list but not the work, the documents, the team or the money. The system that actually replaces the spreadsheets has to hold the relationship and the operation together: the client, the services they are on, the work in progress, the documents behind it, the people doing it and the invoices that result.",
      },
      { type: "h3", text: "Look for connection, not features" },
      {
        type: "p",
        text: "A long feature list is easy to produce. The harder question is whether a task knows which client and service it belongs to, whether a document uploaded by a client appears on the work that needs it, and whether an overdue invoice can be seen next to the work that was delivered. If those links exist, the firm gets one picture. If they do not, you have bought several spreadsheets with better fonts.",
      },
      { type: "h2", text: "Moving without disruption" },
      {
        type: "p",
        text: "Import clients and services first. Run one recurring service, such as monthly GST work, as a structured workflow for a cycle. Bring the team on with their own task lists before switching off the old sheets. The goal is not a big-bang migration; it is a firm where the next filing, the next document and the next invoice are all visible in the same place.",
      },
    ],
  },
  {
    slug: "structuring-recurring-compliance-work",
    title: "How to structure recurring compliance work so nothing is missed",
    excerpt:
      "Recurring work is where most firms lose time. A practical structure: obligations, templates, owners, lead time and evidence.",
    category: "Compliance",
    date: "2026-08-12",
    readingMinutes: 5,
    author: { name: "Pracsphere team", role: "Product" },
    body: [
      {
        type: "p",
        text: "Recurring compliance work has a peculiar property: it is predictable and still gets missed. The dates are known months in advance. The steps are the same every cycle. And yet the week before a deadline is chaos in many firms. The reason is not effort. It is structure.",
      },
      { type: "h2", text: "1. Start from obligations, not tasks" },
      {
        type: "p",
        text: "List what each client owes and how often. A client on monthly GST, quarterly TDS and annual ROC filing has a fixed set of obligations. That list is the source of truth. Tasks should be generated from it, not typed in by hand each month.",
      },
      { type: "h2", text: "2. Turn each obligation into a template" },
      {
        type: "p",
        text: "A filing is a sequence: collect documents, review, prepare, internal review, client approval, submit, record. Write it once as a workflow template with an owner per stage and a time expectation per stage. Every client on that obligation gets the same sequence, and the firm gets comparable data on how long each stage really takes.",
      },
      { type: "h2", text: "3. Give every stage an owner and lead time" },
      {
        type: "ul",
        items: [
          "Document collection should start early enough that a slow client is a nuisance, not a crisis.",
          "Internal review needs a named reviewer, or it becomes optional under pressure.",
          "Client approval should be captured somewhere permanent, not in a message that scrolls away.",
        ],
      },
      { type: "h2", text: "4. Let the system chase" },
      {
        type: "p",
        text: "Reminders for missing documents, notifications for overdue stages and escalation to a manager after a set delay should be rules, not memory. People should be spending their attention on the review, not the chasing.",
      },
      { type: "h2", text: "5. Keep the evidence" },
      {
        type: "p",
        text: "Who uploaded which document, who approved what and when it was submitted should be recorded automatically as part of the workflow. When a question comes up a year later, the answer should be one click away.",
      },
    ],
  },
  {
    slug: "what-a-client-portal-changes",
    title: "What a client portal actually changes for a service firm",
    excerpt:
      "A portal is not a nicer inbox. It changes who does the chasing, where documents live and how clients perceive the firm.",
    category: "Client experience",
    date: "2026-08-20",
    readingMinutes: 4,
    author: { name: "Pracsphere team", role: "Product" },
    body: [
      {
        type: "p",
        text: "Most client communication in a service firm is a request: send this document, confirm this figure, approve this draft, pay this invoice. Email and messaging apps handle requests badly because the request, the response and the thing that was requested end up in three different places.",
      },
      { type: "h2", text: "Requests become items, not messages" },
      {
        type: "p",
        text: "In a portal, a document request is a specific item with a status. The client sees exactly what is outstanding. The firm sees exactly what has arrived. Nobody searches an inbox to find out.",
      },
      { type: "h2", text: "Status becomes visible without asking" },
      {
        type: "p",
        text: "Clients call to ask where things stand because they cannot see it. When work status, deadlines and approvals are visible in their portal, the calls drop and the ones that remain are about substance.",
      },
      { type: "h2", text: "Approvals become records" },
      {
        type: "p",
        text: "An approval given in the portal is timestamped, attributed and attached to the version that was approved. That protects the client and the firm.",
      },
      { type: "h2", text: "The firm looks like it runs the way it says it does" },
      {
        type: "p",
        text: "A structured portal signals a structured firm. For clients comparing providers, that impression is worth more than most marketing.",
      },
    ],
  },
];

export function getPost(slug: string): BlogPost | undefined {
  return blogPosts.find((p) => p.slug === slug);
}

export function formatDate(iso: string): string {
  return new Date(iso).toLocaleDateString("en-IN", { year: "numeric", month: "long", day: "numeric" });
}
