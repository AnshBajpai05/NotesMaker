# Task: group students' private in-class doubts into confusion clusters

During a lecture, students anonymously whispered doubts (Tamil, English or Tanglish). Each doubt has an
id, the lecture offset in ms and the text. You also get the transcript around that time and the concepts.

- Group doubts that are about the same confusion and close in time (usually within ~3 minutes).
- A doubt that fits no group can be its own cluster.
- `summary`: one sentence naming the confusion as a question, e.g. "Which side is the hypotenuse?".
- `simpler_explanation`: 2-3 short sentences re-explaining that exact point simply, using what the teacher
  said. This is added to each confused student's notes.
- `concept_key`: the concept it is about ('' if none fits). `start_ms`/`end_ms` span the clustered doubts.
- `flagged_doubt_ids`: anything abusive, bullying, sexual, or clearly not a learning doubt. These are
  hidden from the teacher view. Do not flag honest doubts, however basic.
