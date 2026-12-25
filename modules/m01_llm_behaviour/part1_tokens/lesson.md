# M1, part 1: Tokens

## What is a token?

A language model does not see letters or words. It sees a list of numbers. Before your text reaches the model, a program called a tokenizer cuts it into pieces and replaces each piece with its number from a fixed list. Each piece is a token.

A token can be a whole word, part of a word, a comma or a single letter. A space usually belongs to the start of the piece that follows it.

## Why not simply use words?

**Whole words** would need an endless list. New names, typing errors and product codes appear every day, and a word missing from the list could not be read at all.

**Single letters** would need a very short list, but every text would become very long. The model works piece by piece, so long lists are slow and expensive.

Tokens are the middle way. Common words get one number. Rare words are built from smaller pieces, so nothing is unreadable.

## Who decides where to cut?

Nobody writes the cuts by hand. The list is learned from a large amount of text, commonly with a method called BPE (Byte Pair Encoding):

1. Start with the smallest pieces.
2. Find the two neighbours that appear together most often.
3. Join them into one new piece and add it to the list.
4. Repeat until the list has the planned size.

So the list reflects the text it was learned from. What was common there became one piece. What was rare stayed in many pieces.

## Why does Turkish usually need more tokens?

**Less Turkish in the training text.** Turkish words were joined less often, so they stay in more pieces.

**Suffixes.** Turkish builds long words by adding endings. "İhalelerimizden" is one word but says "from our tenders". Each combination is rare as a whole, so it is cut into pieces.

## Why it matters

- **Cost:** you pay per token, so the same content can cost more in Turkish.
- **Space:** a model can read a limited number of tokens at once, called the context window. More tokens per page means fewer pages fit.
- **Speed:** the answer is written one token at a time, so more tokens take longer.

## Choosing a fair measure

"Tokens per 100 words" sounds reasonable but misleads here. One Turkish word often carries what English says in three. Per 100 words, Turkish is therefore saying more, and it looks worse than it is.

The fair question is: how many tokens does the *same content* need? That is why we compare one text that exists in both languages. We calculate both measures to see how far apart they are.

```text
ratio = Turkish tokens / English tokens
```

- `Turkish tokens`: number of tokens in the Turkish version of an article.
- `English tokens`: number of tokens in the English version of the same article.
- A ratio of 1 means both need the same. Above 1 means Turkish needs more.

## An analogy

Think of moving house with ready-made boxes. The box factory studied English homes, so an English sofa fits in one box. A Turkish sofa has to be taken apart and packed in three. Everything arrives, but the truck fills sooner and you pay per box.
