# Curriculum

Fourteen modules, 48 sessions of about two hours. Evaluation gets the most time, because every other topic depends on being able to measure whether a change helped.

| Phase | Modules | Sessions | Ends with |
| --- | --- | --- | --- |
| 1. Build and measure | M0–M3 | 9 | A saved baseline score |
| 2. Improve and judge | M4–M6 | 14 | A judge whose error rate is known |
| 3. People and agents | M7–M9 | 12 | One design chosen with evidence |
| 4. Tune and publish | M10–M13 | 13 | A public report |

## How each experiment works

1. **Lesson.** The theory in plain words: why it exists, how it works inside, every formula explained.
2. **Build.** The smallest version that answers the question.
3. **Read.** We stop at the few lines that matter most and go through them, with the libraries they use.
4. **Run.** Numbers and a chart. Then one part is changed or broken on purpose to see what it was doing.
5. **Discuss.** What the result means, and where it stops being valid.
6. **Check.** Questions about the idea, answered in the learner's own words. The aim is understanding, not guessing numbers.

## The running project

An assistant that answers questions about Turkish public procurement law and cites the article it used. One dataset throughout means every technique is compared on the same questions.

**Documents:** Public Procurement Law 4734, Public Procurement Contracts Law 4735, the General Communiqué on Public Procurement, and the yearly communiqués that update monetary limits.

**Why it fits:** answers sit in numbered articles and can be checked. Articles refer to each other and limits change every year, which makes retrieval hard in useful ways. The text is Turkish, so results may differ from English tutorials.

## Phase 1: Build a simple RAG and measure it

### M0. Setup (1 session)

**Question:** can we see what every model call costs?

- **Build:** one function for all model calls, with a log, a cache and a spending limit.
- **Chart:** requested answer length (x) against cost in USD (y).
- **Done when:** a repeated run costs nothing and every call is in the log.

### M1. How an LLM behaves (2 sessions)

**Question:** if I ask the same thing twenty times, how many different answers do I get?

- **Topics:** tokens in Turkish and English, context window, sampling (temperature, top-p), why outputs vary, versioned prompts.
- **Chart:** English tokens of an article (x) against Turkish tokens of the same article (y).
- **Chart:** way of measuring (x) against Turkish tokens divided by English tokens (y): the same text, and per 100 words.
- **Chart:** temperature (x) against share of distinct answers in 20 runs (y), on an open model that still supports temperature.
- **Done when:** you can explain why one good answer proves nothing.

### M2. First RAG and the golden set (3 sessions)

**Question:** where does a simple RAG system fail?

- **Topics:** PDF parsing, chunking, embeddings, cosine similarity, prompts that require a citation. No framework and no vector database yet.
- **Golden set:** 40 questions with the correct answer and article, each approved by hand. Five types: direct lookup, reworded question, monetary limit, several articles at once, not answerable from the documents.
- **Chart:** question type (x) against number of failures (y), split into wrong chunk found and wrong answer written.
- **Done when:** every failure has a named cause.

### M3. Retrieval metrics (3 sessions)

**Question:** did we find the right article, and how sure are we of the score?

- **Topics:** recall@k, precision@k, MRR (Mean Reciprocal Rank), nDCG, bootstrap confidence intervals, paired comparison, development and test split.
- **Chart:** number of chunks returned, k (x) against recall@k (y).
- **Chart:** number of golden questions (x) against width of the 95% confidence interval (y).
- **Done when:** the baseline is saved with its uncertainty.

## Phase 2: Improve it and learn to judge it

### M4. Better retrieval (6 sessions)

**Question:** which technique really helps on our documents, and what does it cost?

- **Chunking:** fixed size, by article, parent retrieval, contextual retrieval.
- **Search:** multilingual against Turkish embeddings, BM25 keyword search, hybrid search with RRF (Reciprocal Rank Fusion), reranker.
- **Query side:** rewriting, sub-questions, filters by document and year.
- **Alternatives:** the whole law in the context window. Then pgvector and approximate search.
- **Chart:** technique (x) against recall@5 with confidence interval (y).
- **Chart:** response time in ms (x) against recall@5 (y), one point per setup.
- **Done when:** the final setup can be defended, including what was rejected.

### M5. Evaluating the answer (3 sessions)

**Question:** the right article was found, so is the answer good?

- **Topics:** correctness, faithfulness, relevance, citation accuracy, refusing when the documents have no answer. Code checks first, a model only where code cannot decide. Metrics by hand, then compared with Ragas.
- **Chart:** number of irrelevant chunks in the context (x) against share of faithful answers (y).
- **Chart:** what the system did (x) against what it should have done (y), as a confusion matrix of counts.
- **Done when:** one command scores the system and lists its ten worst answers.

### M6. LLM-as-a-judge (5 sessions)

**Question:** can we trust a model to grade another model?

1. Label 100 answers pass or fail by hand, with a reason, before seeing any judge output.
2. Split them: 20 as prompt examples, 40 for development, 40 unseen for the final test.
3. Write the judge prompt and measure it against the labels.
4. Read each disagreement. Sometimes the judge is wrong, sometimes the label is.
5. Run the final test once and report it with its uncertainty.

- **Topics:** true positive and true negative rate, Cohen's kappa, pass/fail against 1–5 scales, single against pairwise grading, cheap against strong judges, correcting a pass rate for judge errors.
- **Biases provoked on purpose:** answer order, length, confident style, a model preferring its own output.
- **Chart:** judge prompt version (x) against true positive and true negative rate (y).
- **Chart:** position of the same answer (x) against win rate (y).
- **Chart:** answer length in words (x) against judge pass rate (y), quality held equal.
- **Done when:** both rates pass 90% on the development labels and the test result is reported, or the obstacle is explained.

## Phase 3: Bring in people, then agents

### M7. Human-in-the-loop (3 sessions)

**Question:** which answers should a person check, and how much does that buy us?

- **Topics:** labelling guide, reviewer consistency, review screen, routing uncertain answers, active learning, approval before an action, pausing and resuming, automation bias.
- **Chart:** first label (x) against second label a week later (y), as an agreement matrix of counts.
- **Chart:** share of answers sent without review (x) against error rate among them (y).
- **Done when:** a review threshold is chosen, with its cost in minutes and in errors.

### M8. Agents from scratch (4 sessions)

**Question:** what is an agent once the framework is removed?

- **Topics:** the loop, stop conditions, budgets, tool design, useful error messages, context management, memory.
- **Workflow patterns:** fixed chain, routing, parallel calls, coordinator with workers, writer with critic.
- **MCP (Model Context Protocol):** a server with three tools: search the law, fetch an article, look up a monetary limit. Then the same agent in LangGraph.
- **Chart:** tool description version (x) against share of runs that pick the right tool (y).
- **Chart:** step number (x) against tokens in context (y).
- **Done when:** the loop can be drawn from memory and the MCP server answers a question.

### M9. Agent evaluation and multi-agent (5 sessions)

**Question:** do more agents give better answers, or only bigger bills?

- **Topics:** result against trajectory scoring, success over repeated runs, cost per solved task, typical failures: loops, wrong tool, early stop, lost context.
- **Designs compared on 30 tasks:** plain RAG, one agent with tools, a team of researcher, checker and writer.
- **Chart:** cost per task in USD (x) against success rate (y), one point per design.
- **Chart:** number of repeated runs, k (x) against chance that all k succeed (y).
- **Chart:** step where it went wrong (x) against number of failed runs (y).
- **Done when:** one design is recommended with evidence. "Plain RAG wins" is a valid result.

## Phase 4: Fine-tune, harden and publish

### M10. Fine-tuning with LoRA (4 sessions)

**Question:** when does a small trained model beat a large prompted one?

- **Topics:** prompting against RAG against fine-tuning, supervised fine-tuning, LoRA, QLoRA, data preparation, chat templates, overfitting, forgetting.
- **Task:** turn a procurement clause into fixed fields: topic, article, party, deadline, monetary limit.
- **Chart:** training step (x) against training and validation loss (y).
- **Chart:** number of training examples (x) against share of fields extracted correctly (y).
- **Chart:** cost per 1,000 documents (x) against share of fields extracted correctly (y), one point per approach.
- **Done when:** we can say whether fine-tuning was worth it here, and why.

### M11. Tuning for retrieval and preferences (3 sessions)

**Question:** what else can be tuned besides the answering model?

- **Topics:** embedding model with hard negatives, DPO (Direct Preference Optimization) from M7 reviews, distillation within the provider's terms, quantization.
- **Chart:** k (x) against recall@k (y), before and after tuning.
- **Chart:** bits per weight (x) against task accuracy (y).
- **Done when:** the tuned model is accepted or rejected by the same test as every other technique.

### M12. Production (3 sessions)

**Question:** how do we notice when it breaks?

- **Topics:** tracing, automatic quality tests, sampling live answers, drift, caching, model routing, personal data, prompt injection.
- **Chart:** attack type (x) against share of successful attacks (y), before and after defences.
- **Table:** deliberately broken versions, each detected or missed by the tests.
- **Done when:** a pull request that lowers quality fails by itself.

### M13. Capstone (3 sessions)

**Question:** can the whole system be defended?

- **Build:** a public report, a short demo, a clean README and a design review with a sceptical client.
- **Done when:** "how do you know it works?" is answered with numbers from this repository.

## Reading list

Read after the lesson, not before.

| Module | Source |
| --- | --- |
| M4 | [TurkColBERT benchmark](https://arxiv.org/abs/2511.16528v1), [TR-TEB](https://aclanthology.org/2026.lrec-1.862/) |
| M5, M6 | [AI Evals FAQ](https://hamel.dev/blog/posts/evals-faq/) |
| M6 | [Judging LLM-as-a-Judge](https://arxiv.org/abs/2306.05685), [Judging the Judges](https://arxiv.org/html/2604.23178) |
| M8 | [Building effective agents](https://anthropic.com/engineering/building-effective-agents), [Effective context engineering](https://anthropic.com/engineering/effective-context-engineering-for-ai-agents) |
| M9 | [Demystifying evals for AI agents](https://anthropic.com/engineering/demystifying-evals-for-ai-agents) |
| M10 | [Unsloth notebooks](https://unsloth.ai/docs/get-started/unsloth-notebooks) |
