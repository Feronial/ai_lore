# Parallel texts

`udhr.csv` holds the 30 articles of the Universal Declaration of Human Rights in Turkish and English, one article per row.

- **Source:** the `udhr2` corpus in [nltk_data](https://github.com/nltk/nltk_data).
- **Why this text:** both versions say the same thing article by article, so token counts can be compared fairly.
- **Limits:** the preamble is left out. The Turkish version uses older words such as "hürriyet" and "haysiyet", and contains a few typing errors from the source. They are kept as they are.
