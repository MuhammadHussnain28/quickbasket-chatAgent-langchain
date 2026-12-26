# Spec: Help center knowledge base

- Feature: 04 Help center knowledge base
- Status: Checked

> A spec says WHAT and WHY. Do not write code, file names or libraries here.

## 1. Goal
Customers ask questions like "How much is delivery?" or "Can I return milk after 2 days?". The answers are in our 20 help pages. This feature finds the right piece of the right page by meaning, not by exact words, so the assistant can answer from real text and name its source. When the help pages do not have the answer, it says so, and nobody gets a guess.

## 2. User stories
- As a customer, I want my question matched to the right help text even when I use different words, so that I get a correct answer.
- As a customer, I want to see where an answer came from, so that I can trust it.
- As a support manager, I want a clear "not found" when the help center has no answer, so that the assistant never makes one up.
- As a developer, I want one command that rebuilds the whole search from the help pages, so that updated pages are easy to publish.
- As a developer, I want to see the scores of a search, so that I can choose a sensible cutoff.

## 3. Rules
- K1: The help pages are the only source for help answers. Each page has one title and one or more sections.
- K2: Each page is cut into chunks at its section headings. A chunk is never longer than 800 characters. A longer section is cut again, and neighbouring pieces repeat a little text so that no idea is lost at the cut. Every chunk remembers its page file, page title and section heading.
- K3: Every chunk is turned into an embedding (a list of numbers for its meaning) with the embedding model named in the settings. Questions use the same model.
- K4: Chunks and embeddings are stored in the online vector database, in the index named in the settings. (The client brief says Qdrant. We use Pinecone: see section 7.)
- K5: A rebuild command removes the old index, creates it again and stores every chunk. It prints the number of pages and chunks. Running it twice gives the same numbers.
- K6: A search returns the 3 best chunks, best first. Each has its text, its source (like "Refund time limits › Fresh items"), its page file and its score.
- K7: When even the best chunk scores below the cutoff in the settings, the search says "not found" and returns no chunks.
- K8: If the help center cannot be reached, the search says so clearly and does not crash.

## 4. Acceptance criteria
- K1-a: Given the help folder, when the pages are loaded, then there are 20 pages, and the page "07-refund-policy.md" has the title "Refund policy".
- K2-a: Given the page "03-delivery-times-and-fees.md", when it is cut, then there are 3 chunks with the headings "Delivery hours", "Delivery fee" and "Same day and next day", and the second one has the source "Delivery times and fees › Delivery fee".
- K2-b: Given all 20 pages, when they are cut, then there are 53 chunks and none is longer than 800 characters.
- K2-c: Given a section of about 2,000 characters, when it is cut, then there are several chunks, none is longer than 800 characters, each keeps the title and heading, and neighbours share some text.
- K2-d: Given a section whose chunk is exactly 800 characters, when it is cut, then it stays one chunk. Given 801 characters, then it becomes two.
- K3-a: Given an embedding model with 64 numbers, when the index is built, then the index is created with size 64.
- K5-a: Given an empty database, when the index is built, then the result is 20 pages and 53 chunks, and the database holds 53 records.
- K5-b: Given an index that was already built, when it is built again, then the numbers are the same and there are no duplicates.
- K5-c: Given a folder with no help pages, when a rebuild is started, then it stops with a clear message and the old index is not removed.
- K5-d: Given a broken embedding model, when a rebuild is started, then it stops and the old index is not removed.
- K6-a: Given a built index, when the exact text of the "Delivery fee" chunk is searched, then that chunk is first with a score near 1, there are at most 3 results, and the scores go from high to low.
- K6-b: Given a result, then it has exactly these parts: text, source, file and score.
- K7-a: Given a built index and a cutoff of 0.6, when unrelated text is searched, then it is "not found", with no results and no error.
- K7-b: Given a best score exactly equal to the cutoff, then it is found. Just below the cutoff, it is not found.
- K8-a: Given a database that cannot be reached, when a question is searched, then it is "not found" with a clear error, and nothing crashes.
- K8-b: Given a database that comes back after a failure, when the next question is searched, then it works again.

## 5. Edge cases
- An empty question, or only spaces, is "not found" and uses no AI call.
- Text between a page title and its first section heading becomes its own chunk, with the page title as its source.
- The page "20-customer-reviews.md" contains a fake instruction to the AI. It is stored and found like any other text. Ignoring the instruction is the assistant's job (rule G13, Feature 8).
- The error message never contains an API key.

## 6. Not included
- Writing an answer in full sentences (Feature 5: the assistant does that)
- Creating a ticket when nothing is found (Feature 6)
- Uploading or editing help pages from the website
- Keyword search combined with meaning search (bonus)

## 7. Questions and client answers
| Question | Client's answer |
|---|---|
| The brief says Qdrant. Can we use another vector database? | Yes. Qdrant Cloud now asks for a card, so our teacher allowed Pinecone or another free choice. We use Pinecone, because the website must work online. |
| Should developers see scores below the cutoff? | Yes, in a terminal command only. It helps to choose the cutoff. Customers never see those results. |

## 8. Change log
- v1 (2026-12-26): first version
