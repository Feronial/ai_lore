# M0. Setup: see what every model call costs

## The idea

An LLM call looks like a function call: text goes in, text comes out. It differs in three ways that matter for everything we build later.

**It costs money by length.** The provider counts tokens, small pieces of text that are often shorter than a word. It charges one price for tokens you send and a higher price for tokens the model writes. Some models also write hidden reasoning first, called thinking tokens. You do not see them, but they are billed as output.

**It is slow.** A call can take seconds. Two hundred test questions, repeated for five variants, is a thousand calls.

**It can answer differently each time.** The same question does not guarantee the same text.

So before building anything clever, we put one door in front of the model. Every call passes through it, and the door does four jobs.

| Job | Why we need it |
| --- | --- |
| Log | Later we ask "why was this answer wrong?" and need the exact prompt |
| Price | A technique that is 2% better and ten times dearer may not be worth it |
| Cache | Repeating a run should cost nothing and give the same input to our metrics |
| Limit | A bug inside a loop must not empty the budget |

## The cost formula

```text
cost = input_tokens  / 1,000,000 * input_price
     + output_tokens / 1,000,000 * output_price
```

- `input_tokens`: size of everything we sent.
- `output_tokens`: size of everything the model wrote, thinking included.
- `input_price`, `output_price`: USD per one million tokens.

We divide by one million because prices are quoted per million tokens.

## A trap in the cache

A cache returns the saved answer when it sees the same question. In M1 we ask one question twenty times to see how much the answers vary. A simple cache would return the first answer twenty times, and we would wrongly conclude that the model never varies.

The fix is a sample number stored with each call. Question A with sample 1 and question A with sample 2 count as different calls.

## An analogy

Think of a taxi with a meter and a trip book. The meter shows the price of each ride, the book records where you went, and you agreed a maximum before getting in. The cache is remembering an address you already asked for, so you do not pay to ask again.
