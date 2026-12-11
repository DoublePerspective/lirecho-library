# Lirecho Library

Free public-domain ebooks for [Lirecho](https://play.google.com/store/apps/details?id=com.doubleperspective.lirecho), the audiobook player and ebook reader by Double Perspective.

The books are published as release files in this repository. The app reads the catalog at `https://doubleperspective.com/library/opds/root.xml`.

## Which books
- Only books whose authors, translators and editors all died before 1931. Such works were published before 1931, so they are in the public domain in the United States, Canada, the European Union and most other countries. A few countries have longer terms: check your local rules.
- Chosen from the most-read titles in Project Gutenberg's public catalog data, in 11 languages.
- The texts come from public-domain editions transcribed by Project Gutenberg volunteers. As Gutenberg's licence allows, the Project Gutenberg name, header and licence have been removed, which leaves plain public-domain texts. Project Gutenberg has not reviewed or endorsed these files.

## Rebuild
`tools/parse_rdf.py` (catalog data) → `tools/select_books.py` (selection rules) → `tools/fetch_clean.py` (download from Gutenberg's mirror, 2 s apart, and clean) → `tools/build_opds.py` (OPDS 1.2 catalog).

## Problems
Wrong book, bad text or a rights question: doubleperspective.contact@gmail.com. Anything raised about rights is removed while it is checked.
