<!-- Converted from NotesMate_Feature_Spec.docx -->
# NotesMate

Voice-first learning platform for schools · Feature specification (Education Track)

Nov 29, 2026 · Praveena Anand · Scaler × Wispr Flow, “India Runs on Voice”

| In one line: NotesMate turns every class into structured, bilingual notes the moment the bell rings. It sends them to every student, including the ones who were absent, and to parents as a voice note in their language. Every doubt, quiz and spoken explanation then makes those notes better. |
|---|

Why the name: every student gets a study mate that takes the notes for them, in their language, and never misses a class. The product is built by voice with Wispr Flow and uses the Wispr Flow API for speech-to-text.

## 1. Problem statement

In most Indian schools, what the teacher says in class disappears when the period ends. There is no lecture record. A student's “notes” are whatever they managed to copy into a notebook, and the best notebook in the class gets borrowed and photocopied for a whole year. School apps carry fees, attendance and circulars, but not the learning itself.

The people who lose most are the ones the system already struggles to serve:

- **The absent student.** Class ends at 9:50. A student home sick waits until 5 pm for a friend to send photos of notes, or gets a one-line message: “Read lesson 12.” A day of learning is lost.
- **The first-generation learner.** They understand in Tamil but write exams in English, and rarely raise a hand to ask a doubt in front of the class.
- **The parent who can't read the notebook.** They want to help but can't follow English notes, circulars or report cards, so they pay for tuition of uneven quality instead.
- **The teacher.** They see marks, not understanding, and spend hours on quizzes, registers and paperwork instead of teaching.
- **The principal.** They have no view of syllabus coverage or learning gaps until exam results arrive, when it is too late to act.

### The numbers

- 27% of students in India take private coaching alongside school, rising to nearly 2 in 5 at secondary level (NSS Comprehensive Modular Survey: Education, 2025).
- By Classes 11–12, household spending on tuition nearly equals spending on school itself (CEDA, Ashoka University).
- About 76% of Class 3 children can't read a Class 2-level text (ASER 2024), so gaps start early and compound.

## 2. Who it's for

| User | Their pain today | What NotesMate gives them |
|---|---|---|
| Student | Patchy notebook notes, lost days when absent, silent doubts, English-only material | Clean bilingual notes after every class, a place to ask doubts privately, voice revision |
| Teacher | Repeats lessons, can't tell who understood, heavy quiz and register work | Notes, quizzes and attendance by voice; a view of exactly which concept each student missed |
| Parent | Can't read English notes or circulars; depends on tuition | A short daily voice note in their language: what was taught, plus one question to ask the child |
| Principal / admin | No visibility of teaching or learning until exams | Syllabus coverage, concept mastery by class, at-risk students, voice reports and circulars |

## 3. Gaps in today's school systems

For the core job, which is capturing and sharing what was taught, schools today have close to nothing. Everything below runs on paper, WhatsApp forwards and memory.

| Need | What schools use today | The gap |
|---|---|---|
| Notes of the actual lecture | Student's own notebook; borrowed notebooks; textbook | No record of what this teacher said, in this class, today |
| Catch-up for absent students | Friends' WhatsApp photos; “read lesson 12” | Hours of delay, incomplete and often unreadable |
| Learning in mother tongue | English or state-board textbooks | No bridge between the language students think in and the one they write exams in |
| Asking doubts | Raising a hand in class | Shy and first-generation students never ask |
| Knowing who understood | Unit-test marks, weeks later | Marks don't show which concept was missed |
| Parent involvement | Paper diary, English circulars, PTMs | Parents who can't read are locked out |
| Attendance and admin | Paper registers or typed entries in an ERP | Time-consuming; data never connects to learning |

## 4. What NotesMate solves

- **No lost classes:** notes reach every student, present or absent, within minutes of the bell.
- **No language barrier:** notes are side by side in the mother tongue and English, and can be read aloud.
- **No silent doubts:** students can whisper a doubt privately during class, and the teacher sees where the class got confused.
- **No guessing:** teachers and principals see which concept each student missed, not just marks.
- **No locked-out parents:** everything a parent needs arrives as a voice note in their language.
- **Less dependence on tuition:** the school's own teaching follows the child home in a form the family can use.

## 5. Our USP vs existing systems

Today's tools solve neighbouring problems. School ERP and communication apps handle fees, attendance and circulars. LMS tools handle typed assignments. Content and tuition apps teach generic lessons. None captures your own teacher's lecture and turns it into notes for every child and parent.

| Capability | Notebook + WhatsApp | School ERP / comms apps | LMS (assignment-based) | Content & tuition apps | NotesMate |
|---|---|---|---|---|---|
| Notes of your own teacher's lecture | Partial (copied by hand) | No | No | No (generic content) | Yes, automatic |
| Delivered to absent students right after class | Hours later, if at all | No | Only if teacher uploads | No | Yes, in minutes |
| Mother tongue + English side by side | No | Rarely | Rarely | Some languages | Yes |
| Works for parents who can't read (voice) | No | No | No | No | Yes |
| Shows which concept each student missed | No | No | Marks only | Within the app only | Yes, per concept |
| Private in-class doubts tied to the lecture moment | No | No | No | No | Yes |
| Extra teacher effort needed | n/a | Typing | High (create and upload) | n/a | Near zero (teach normally) |

### Our five USPs

- **Living Notes from the real lecture:** the only system that turns what your teacher actually said into notes, automatically.
- **Missed-class catch-up:** absent students and their parents get the day's notes, a voice summary and the homework within minutes, not at 5 pm.
- **Voice-first for everyone, including non-reading parents:** speak to create, listen to consume, in Indian languages.
- **Notes that improve themselves:** every wrong quiz answer, missed point or doubt adds a “Revise this” box to that student's notes.
- **Understanding, not just marks:** teachers and principals see the exact concept a student missed (“12 of 40 don't know which side is the hypotenuse”).

## 6. Core feature: Living Notes

Every student has one notebook that fills itself from everything they do by voice. Notes are the hub; every other feature feeds into them.

- **Class to notes.** the teacher's lecture, or the student's 1-minute spoken recap in Tanglish, becomes structured notes: headings, key points, formulas written properly (a² + b² = c²), and key terms explained.
- **Bilingual, side by side.** notes in the student's mother tongue and in English. Students understand in Tamil but write exams in English; this bridges the two.
- **Teacher review and publish (new).** the teacher sees the draft notes after class, fixes anything by voice (“change point 3 to…”) and publishes in one tap. Nothing reaches students without the teacher's approval.
- **Syllabus-tagged (new).** each note is tagged to the chapter, topic and textbook page (state board, CBSE or ICSE), so students can revise by chapter and principals can track coverage.
- **Gaps added automatically.** anything the student got wrong in explain-back, a quiz or a doubt is added to the notes as a “Revise this” box with a simpler explanation.
- **Timestamped to the lecture.** each note links to the moment in the lecture it came from, so the student can replay that part.
- **Voice search.** “What did ma'am say about the hypotenuse last week?” finds the exact note.
- **Voice editing.** “Add an example to this point” or “Make this simpler” updates the note.
- **Download and share in any language (new).** export as PDF, send to WhatsApp or play as audio, in any supported language.

## 7. Missed-class catch-up (new)

This is the problem from our original idea: a student who missed school should never lose the day.

- Class ends at 9:50. Attendance (taken by voice) already knows who was absent.
- By 9:55, each absent student gets the published notes, a 2-minute voice summary and the homework, in their chosen language.
- **The parent gets a short voice note:** “Today in maths, Class 8B learnt Pythagoras' theorem. Notes are in Arjun's app. Ask him: which side is the longest?”
- A 3-question catch-up quiz checks understanding; any gaps go into “Revise this”.
- The teacher sees who has caught up and who hasn't, without chasing anyone.

## 8. Student features

Students learn by talking: asking, explaining and revising out loud in their own language.

- **Explain it back.** the student explains a concept (e.g. Pythagoras' theorem) out loud in any language. The AI checks meaning, not exact words, against key concepts: “You got right-angled triangle and a² + b² = c²; you missed that c must be the hypotenuse.” It asks one follow-up question and adds the gap to the notes.
- **Voice doubt explainer.** “Why is it a² + b² = c²?” gets a step-by-step answer in the student's language, with a simple diagram.
- **Notes to quiz and flashcards.** one tap turns any note into a spoken revision quiz or flashcards.
- **Daily spoken revision.** 5 minutes a day of voice revision on the notes the student is weakest on.
- **Read aloud.** any note or textbook page read aloud in the student's language, at a speed they choose.
- **Progress by voice.** “What should I study today?” gets an answer based on their gaps.
- **Exam revision pack (new).** before a test, all lecture notes, gaps and past mistakes for the chapter are compiled into one short revision guide and a 10-minute audio recap.
- **Accessibility mode (new).** large text and dyslexia-friendly fonts, full read-aloud for low-vision students, and captions of the lecture for hard-of-hearing students.

## 9. Teacher features

Teachers speak once and get notes, quizzes and a view of what each student understands.

- **Lecture to class notes.** the spoken lesson becomes notes, reviewed and published to every student in their own language.
- **Speak-to-quiz.** “Make 5 questions on Pythagoras, 2 easy and 3 hard, in Tamil and English” gives a ready quiz with answers.
- **Explainer maker.** “Explain Pythagoras for Class 8 with a village example” gives a short explainer and diagram the teacher can share.
- **Understanding dashboard.** from explain-back and quiz results, see which concept each student is missing (“12 of 40 don't know which side is the hypotenuse”), not just marks.
- **Oral assessment.** the teacher asks the class to explain a topic by voice and gets every answer graded with a short reason.
- **Lesson plan by voice.** “Plan tomorrow's 40-minute class on triangles” gives an outline the teacher can edit by voice.
- **Homework by voice (new).** “Homework: exercise 6.2, questions 1 to 5, due Friday” goes to students and, as a voice note, to parents.
- **Substitute handover (new).** a substitute or new teacher sees exactly where each section stopped, what was taught and where the class struggled.
- **Next-class recap (new).** the top 3 confusions from today's class become a ready 5-minute recap to open tomorrow's class.

## 10. Parent features (new)

Parents take part through voice alone, even if they can't read.

- **Daily “what was taught” voice note.** two lines in their language, plus one simple question to ask their child.
- **Absence alert with catch-up.** if the child is absent, the parent hears what was missed and that the notes have been sent.
- **Weekly update.** “Kavya practised 4 days this week and understood Pythagoras; she needs to revise fractions,” as a voice note in Tamil.
- **Voice circulars.** school announcements arrive as a voice note in the parent's language.
- **Ask the teacher by voice.** parents leave a voice question in their language; the teacher gets it translated and replies by voice.

## 11. Principal and admin features

The school runs its paperwork and parent communication by voice, and gets a live view of learning.

- **Voice attendance.** the teacher says “All present except Ravi and Meena,” and the register is updated. Absences trigger catch-up automatically.
- **Voice circulars to parents.** the principal speaks once, and every parent gets a voice note in their own language.
- **School overview.** concept mastery by class and section, and a list of students at risk of falling behind (including repeated absences).
- **Syllabus coverage tracker (new).** planned vs actually taught, per class and subject, built automatically from the published lecture notes.
- **Voice reports.** “How did Class 8B do in maths this month?” gets a spoken and written summary.
- **Lecture archive (new).** a searchable record of what was taught, useful for inspections, board audits and next year's planning.

## 12. Novel add-ons (our winning edge)

These two features are what set NotesMate apart from transcription and quiz apps.

### “Didn't Get It”: silent doubts pinned to the moment

First-generation students rarely raise their hand. During class, any student can tap and whisper a doubt in any language (“hypotenuse na enna?”). It is anonymous to classmates.

- Each doubt is pinned to the exact moment in the lecture.
- The teacher sees a live confusion map (“9 students confused at minute 12”), with the doubts grouped into one sentence.
- Each confused student's notes fix themselves at that spot with a simpler explanation in their language.
- The admin view shows trends across classes (“Hypotenuse confused 3 sections this week”).
- **Build time:** about 3–4 hours on top of Living Notes.

### Teach Amma: the student teaches the parent at home

In the evening, the student explains the day's lesson out loud to a parent in Tamil while the app listens.

- It checks the student's understanding and adds any gaps to their notes.
- It gives the parent a short voice summary in their language, plus one simple question to ask the child.
- First-generation parents usually can't help with homework or read report cards; this brings them into learning through voice alone.
- **Build time:** about 2–3 hours, reusing Explain it back.

## 13. How it works

- **Capture:** the teacher's phone (or a low-cost clip-on mic) records the class; students can record a spoken recap.
- **Transcribe:** Wispr Flow API for speech-to-text, with Sarvam as fallback for Tamil and other Indian languages.
- **Structure:** an LLM (Claude or GPT) with strict JSON output creates headings, key points, formulas, key terms and quiz questions.
- **Review:** the teacher approves or edits by voice, then publishes.
- **Deliver:** app, WhatsApp, PDF and voice note, in each student's and parent's language; absent students first.
- **Learn:** explain-back, doubts, quizzes and revision feed results back.
- **Improve:** gaps become “Revise this” boxes; dashboards update for teacher and principal.

### Tech stack

| Layer | Choice |
|---|---|
| Speech-to-text | Wispr Flow API (Sarvam as fallback for Tamil) |
| Language model | Claude or GPT with JSON output for notes, grading and quizzes |
| Text-to-speech | Sarvam or Google text-to-speech |
| Backend | FastAPI |
| Frontend | React mobile web app (installable, works on low-end Android) |
| Database | SQLite or Supabase |
| Deploy | Vercel + Render |
| Low-bandwidth (new) | Record offline and upload when connected; notes cached on the phone; parents can receive notes on WhatsApp without installing anything |

Build it by voice with Wispr Flow, and record a short clip of that for the submission.

## 14. Privacy and safety (new)

- Parental consent for every student under 18, in line with India's Digital Personal Data Protection Act, 2023.
- **Teacher approves before publishing:** no AI-generated note reaches students unreviewed.
- Audio deleted after notes are created (school can choose a retention period); student voices are never used to train models.
- Doubts are anonymous to classmates, with a filter for abusive content.
- **Role-based access:** students see their own notes and progress; parents see only their child; principals see class-level views.

## 15. Build priority

Build the must-haves first, then the novel features; everything else is a stretch goal or the roadmap.

| Priority | Feature | Side |
|---|---|---|
| Must | Living Notes: voice to structured bilingual notes | Core |
| Must | Missed-class catch-up: notes + voice summary to absent students and parents | Student / Parent |
| Must | Explain it back (Pythagoras), gaps added to notes | Student |
| Must | Speak-to-quiz + basic understanding dashboard | Teacher |
| Must | Voice circular to parents as a voice note in their language | Admin / Parent |
| Novel | “Didn't Get It”: doubts pinned to the lecture moment, confusion map | All |
| Novel | Teach Amma | Student + parent |
| Stretch | Teacher review and publish, voice attendance, voice search over notes | Teacher / Admin / Student |
| Roadmap | Lesson plans, oral assessment, syllabus coverage tracker, exam revision pack, accessibility mode, parent voice questions, daily spoken revision | All |

## 16. Demo story (2 minutes, Pythagoras throughout)

- The teacher teaches Pythagoras; notes appear in Tamil and English.
- At minute 12, several students whisper “Didn't Get It” doubts; the teacher's map shows a spike, and their notes fix themselves.
- The bell rings at 9:50. Arjun, home sick, gets the notes and a Tamil voice summary at 9:51; his father hears what was taught.
- Kavya explains the theorem back in Tanglish, misses “hypotenuse”, and her notes add a “Revise this” box.
- The teacher makes a quiz by voice; the dashboard shows the gap across the class.
- The principal sends a circular; a parent receives it as a Tamil voice note.

## 17. Impact and success metrics (new)

| Metric | Today | Target with NotesMate |
|---|---|---|
| Time for an absent student to get the day's notes | Hours (often never) | Under 10 minutes |
| Students who ask at least one doubt per week | A few confident students | Most of the class, via private doubts |
| Teacher time on quizzes, registers and circulars | Several hours a week | Cut by half or more |
| Parents who know what was taught this week | Very few | Every parent, by voice |
| Concept mastery on re-test after “Revise this” | Not measured | Tracked per concept, per student |

Targets are goals to test in a pilot, not measured results.

## 18. Business model and roadmap (new)

- **Private schools:** an annual per-student subscription, sold to the school.
- **Government schools:** free, funded through state education departments or CSR partnerships.
- **Roadmap:** more Indian languages; a phone-call (IVR) line for parents with basic phones; board-exam revision packs; integration with existing school ERP apps for attendance and timetables.

## 19. Pitch line

| “In every classroom, the students who most need to ask never do, and the ones who miss a day never catch up. NotesMate lets every student learn, ask and revise by voice in their own language, and turns all of it into notes that get better every day.” |
|---|

### Sources

- **NSS Comprehensive Modular Survey:** Education 2025, private coaching (Careers360): https://news.careers360.com/27-of-students-rely-on-private-coaching-urban-participation-higher-cms-education-survey-2025
- **Rising cost of learning, coaching by grade (IDR):** https://idronline.org/article/education/the-rising-cost-of-learning-in-india/
- **Shadow classrooms:** grip of private tuitions (CEDA, Ashoka University): https://ceda.ashoka.edu.in/shadow-classrooms-grip-of-private-tuitions-on-indian-education/
- **ASER 2024 reading levels (Careers360):** https://news.careers360.com/aser-report-government-school-outshine-private-pre-primary-student-enrollment-drop-arithmetic-reading-maths-covid-education-survey/amp