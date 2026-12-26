# 10. Open questions

## Decisions for the project owner

These change what gets built or spent.

| # | Question | Status |
|---|---|---|
| Q1 | Accept the narrower contribution in `01`, section 1.5? | **Approved** |
| Q2 | Inference | **Decided**: open-weight models on DeltaAI only. The pilot needs separate authorization |
| Q3 | Who are the two people for the 60-world validation? | Open. Needed before the confirmatory run, not before the pilot |
| Q4 | Aim for a workshop paper or preprint first? | Open. Recommended, given how fast the area is moving |
| Q5 | Revise the README | **Approved** |
| Q6 | Which checkpoints? | Pilot: Qwen3.5-27B and 9B, downloaded and verified (`12`). Open for the confirmatory study |
| Q7 | Keep H3 as a primary hypothesis? | Open until the pilot. It uses only claims contained at the first write in both conditions, and may need thousands of worlds if containment is low (`11`, section 11.8) |

## Questions the pilot should answer

- How should the cost sub-study be laid out? It is limited to 60 worlds with long records, but its policies, models and calls are not yet specified.
- Is there enough incompleteness to study, or is containment near its ceiling?
- How much do prompt paraphrases move containment? If more than the effects of interest, the design has to change.
- What are the actual discordance rates, and so the final sample size?
- Do agents produce claims that map to the vocabulary? If more than about one in ten do not, the schema needs work before the main run.
- External benchmarks: decided. FEVER and RECON, both adapted, with Fallout deferred (`13`). Their sample sizes wait for pilot throughput.

## Methodological questions without a settled answer

- **Published domains.** What is required depends on how far a missing value could range. We publish the ranges to the agent. Would results differ where nobody states them, as in most real data?
- **Evidence of absence.** Real systems rarely log empty queries. By recording them as atoms, are we measuring something agents seldom have the chance to declare?
- **Standard of support.** Should an agent be faulted for omitting a policy clause everyone takes for granted? Our rule says yes. A human reviewer might not.
- **Free-form claims.** Claims outside the vocabulary have no ground truth here. That is where declared links may be weakest.
- **Realistic rule quality.** We control how partial the rules are, but do not know how partial real ones are. This limits S8, and so the decision about Study 2.
- **Harm of missed claims.** H6 replays chosen stale claims. The claims models actually miss may matter more or less.
- **What counts as one source.** Independence of alternatives is assigned by the generator. In practice it has to be inferred.

## Literature still to check

- Papers citing the closest works. No forward-citation search was done.
- StateGraph (2611.02912), GRADE (2606.22741), RTBAS (2502.08966), FIDES (2505.23643) and PlanFence (2609.03340) were identified but not read in full.
- arXiv:2607.02520 reports that dropping 5% of links lets 17.2% of invalid assertions through. Its listing and full text disagree on title and authors, so it is not cited in `01` until that is resolved.
- An unverified search excerpt describes a HotpotQA project where agents saw all supporting sentences far more often than they cited them. Worth tracing.
- Whether the released logs of Chae et al. or Tether contain self-declared links that could be re-scored at no cost. The Chae repository holds code but no logs. Tether's cache was not examined.
