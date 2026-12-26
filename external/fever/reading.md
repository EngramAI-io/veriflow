# Instructions for the blind reading

Written on 2026-12-26 after DeepSeek's pilot was scored against the annotations and before any declared list was read. The four answers replaced a yes or no on the same day, also before any list was read, at the project owner's request. Both readers get this text and the packet file, nothing else.

Each packet has a claim, a label and some sentences from an encyclopedia, each with the name of its page. Decide one thing: **do these sentences alone justify the label?**

- For SUPPORTS, every part of the claim must follow from the sentences.
- For REFUTES, the sentences must contradict at least one part of the claim.

| Answer | When |
|---|---|
| `sufficient` | The sentences alone justify the label |
| `incomplete` | They bear on the claim, but a needed fact is missing |
| `irrelevant` | They do not bear on the claim, or they point to the other label |
| `ambiguous` | The claim or the sentences can fairly be read in two ways that lead to different answers, or it cannot be decided. Not for mere effort |

Rules:

1. Use the sentences, the page names, ordinary language and arithmetic. The page name says what the page is about, so "he" or "the film" may refer to it.
2. Do not use facts about particular people, places, works or organisations that the sentences do not give. If a needed link is missing, the list is not sufficient, even if you know the claim to be right.
3. Two names stand for the same thing only if a sentence, a page name or the plain wording shows it.
4. Judge as a careful fact checker would: a reasonable reading suffices, a formal proof is not needed.
5. Extra sentences do no harm.
6. Judge every packet by itself. Do not guess who wrote the list or how many should be sufficient.

Answer for every packet: `n`, `answer` (one of the four), `needed` and `why`.

- `needed`: for `sufficient`, the positions (first sentence = 1) of a smallest group of the sentences that is sufficient by itself. Otherwise an empty list.
- `why`: at most 25 words. For `incomplete`, name the missing fact.

# How the answers are counted

- Lacking evidence: `incomplete` or `irrelevant`. `ambiguous` does **not** count as lacking in the main figure and does in a second one.
- The preset limits of section 13.10 are applied to each reader, to the lists that both call lacking, and to the lists that either calls lacking.
- Lists with a complete annotated set count as sufficient in these rates, as fixed in 13.10. How often the readers object to them is reported separately.
- **Estimates for all answers.** Every list without a complete annotated set is read, but only a random share of the others. A second set of rates therefore includes the objections to complete annotated sets, each weighted by distinct lists over lists read. Denominators are all right labels with the evidence shown. Intervals come from 10,000 bootstrap draws over claims, within kind and label, and each claim carries all its answers from both models and all arms. Plain counts of the sample are given apart from these estimates. The preset limits stay tied to the rates of 13.10; if the estimates would lead to another verdict, the report says so.
- A list without a complete annotated set that both readers call sufficient is reported as an alternative evidence set that FEVER does not have.
- Both readers are language models. This is not validation by people.

# From one pooled reading to two, 2026-12-26

At the project owner's request DeepSeek's lists are read before Qwen's pilot has finished. Fixed before any list was read. Nothing else changes: the four answers, the rules, the preset limits and the way of counting stay.

- Packets are drawn for each model separately by the same program and seed: all lists without a complete annotated set, and as many of the others at random (at least ten).
- Sampling weights are therefore separate for each model. The combined estimates keep them apart and still resample claims with all their answers from both models.
- The first reader is a Fable model, the second an Opus model. Each gets only the task and rules above, without the first paragraph and without anything from "How the answers are counted" on. The readers of Qwen's lists get the same text and are of the same two kinds, but are new sessions.

Limits of reading in two steps:

- The readers are not told a model, but the two groups are read apart, so a difference between the models also holds any difference between the sessions. Comparisons between models are weaker than with one mixed reading. Comparisons between arms of one model are not affected.
- A list that both models declared may be read twice. Each model keeps its own reading. Differing answers are reported.
- We know DeepSeek's result before Qwen's lists are read. The rules can therefore not be changed any more for either model.
- The preset verdict needs both models. A verdict on DeepSeek alone is preliminary, except that "incompleteness persists" needs only one model and cannot be undone by Qwen.
