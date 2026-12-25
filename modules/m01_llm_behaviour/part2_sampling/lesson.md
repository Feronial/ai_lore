# M1, part 2: Why does the answer change?

## One token at a time

A model does not plan a full answer and then print it. It writes one token, reads everything again including that token, and writes the next one.

At each step it gives every token in its list a score: how well would this piece continue the text? The scores are turned into probabilities that add up to 100%. Then one token is drawn.

That draw is where variety comes from. The probabilities are the same for the same text. The draw is a weighted lottery, so a token with 60% wins often, but not always.

One different token early on changes everything after it, because the model reads its own words as part of the text.

## Temperature

Temperature changes how uneven the lottery is, before the draw.

```text
probability of a token = exp(score / T) / sum of exp(score / T) over all tokens
```

- `score`: how well the model thinks the token fits. Also called a logit.
- `T`: the temperature.
- `exp`: a function that turns any score into a positive number and makes higher scores stand out.
- `sum`: the same calculation for every token, added up, so that the probabilities total 100%.

What dividing by `T` does:

- **Low T** makes the differences between scores larger. The favourite takes nearly everything.
- **T = 1** leaves the model's own probabilities unchanged.
- **High T** makes the differences smaller. Weak tokens get a real chance.
- **T = 0** cannot be divided by. By agreement it means: always take the favourite, no lottery.

Temperature adds no knowledge. It only decides how often the model leaves its first choice.

## The question matters as much as the setting

If the model is sure, one token holds nearly all the probability and moderate temperatures change little. If many continuations are equally good, even a low temperature gives variety.

## Top-p, briefly

Top-p removes the weak candidates before the draw. With top-p 0.9, only the strongest tokens that together reach 90% stay in the lottery.

## Why we use an open model here

Current Gemini models ignore temperature, so we cannot turn that knob there. A small open model on our own computer lets us turn it. We also ask Gemini the same questions, with no knob, to see how much it varies as it is.

## Why it matters

One good answer may be a lucky draw, and one bad answer may be an unlucky one. To know how a system behaves, ask several times and look at the spread.

## An analogy

Think of a customer choosing in a restaurant. At low temperature they order their favourite every time. At high temperature they pick almost at random from the menu. The menu and their taste did not change, only how adventurous they feel. If the menu has a single dish, their mood makes no difference.
