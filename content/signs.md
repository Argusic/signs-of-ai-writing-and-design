# Signs of machine-written text

The list behind `content/scan.py`, and the reading guide for the signs no script can judge.

## How to judge
- One sign proves nothing. People use every word on this page. Several signs in one text are what a reader notices.
- Repair the sentence, not the word. If a line says nothing with "boasts", it still says nothing with "has". Put a fact in it or cut it.
- This is an editing tool. It cannot tell you who wrote a text, and it must not be used to accuse anyone.

There are three levels: **hard** (one is enough to fail), **fix on sight** (repair it, no counting) and **density** (fails only when signs pile up).

## Hard signs
| Sign | Examples | Repair |
|---|---|---|
| Chatbot talk | "I hope this helps", "Certainly!", "Would you like me to", "let me know" | Delete |
| Agent narration | "Let me check", "Now let me", "I'll now", "I have full verification" | Delete; quote command output only |
| Refusals and cutoff notes | "As an AI language model", "as of my last knowledge update" | Delete, then reread the draft: it is often unfinished |
| Placeholders | "2025-XX-XX", "INSERT_SOURCE_URL", "[Your Name]", a link to example.com | Fill in the real value or delete the sentence |
| Tool tokens | "oaicite", "contentReference", "turn0search0" | Delete |
| Chat-tool tracking in links | `utm_source=chatgpt.com`, `utm_source=openai`, `utm_source=copilot.com`, `referrer=grok.com` | Keep the link, drop the parameter |
| Markdown that shows as text | a stray `**`, a code fence printed on the page | Render it or remove it |
| A sentence that stops | a line ending in ", and", " and", a comma or "..." | Finish it or cut back to the last whole sentence |

## Fix on sight
The scanner does not look for these.

| Sign | Repair |
|---|---|
| Every Section Heading In Title Case | Sentence case |
| Bold scattered through paragraphs, or a list where every line is a bold label and one sentence | Bold only the one point that matters |
| Emoji in headings or bullets | Remove |
| Curly quotes mixed with straight ones | One style, straight by default |
| Several H1s, or an H2 followed by an H4 | One H1, no skipped level |
| A sentence that announces the section ("In this section we will explore") | Delete it and start with the content |

## Density
A text fails when any one of these is true:
1. 3 or more watched words per 1,000 words. A shorter text counts as 1,000 words, so 3 in a caption also fail.
2. One pattern used 3 or more times.
3. 3 or more different patterns, once each.

The limit of 3 is a working limit we chose for our own editing: the smallest number that is more than a coincidental pair. It is not a measured error rate. Change it with `--threshold`.

### List A: watched words
| Word or phrase | Plainer choice |
|---|---|
| boasts | has |
| showcase, showcasing | show |
| utilize | use |
| leverage (verb) | use |
| delve, deep dive | look at |
| additionally (opening a sentence) | also, or start with the fact |
| align with, aligns with | match, fit |
| bolster, bolstered | support, add to |
| crucial, pivotal, vital role | say why it matters |
| enhance, enhanced | improve, with the measured gain |
| foster, fostering | build, help |
| garner | get, earn |
| highlight (verb), underscore (verb) | show, name |
| interplay | say how one affects the other |
| intricate, intricacies | complex, details |
| landscape (abstract) | market, range |
| meticulous, meticulously | careful, or delete |
| robust | strong, or name the material or test |
| tapestry | delete |
| testament, is a testament to | shows |
| valuable (insights, addition) | useful, or say what the reader gets |
| vibrant (display, colors) | bright, or the measured value |
| enduring, lasting legacy, indelible mark | delete |
| multifaceted | name the sides |
| nestled, in the heart of | in, at |
| renowned, groundbreaking, exemplifies, commitment to | the fact behind the claim |
| diverse array, wide array | the count ("14 models") |

### List B: weak words
Ordinary words that are only worth a look when one repeats 3 or more times in a text; they never fail it: challenge, clearer, dependable, echoed, matters, practical, prioritize, quietly, steady, universally, key (adjective). Labels such as "Key specs" are not counted.

### Patterns
| Pattern | Looks like | Do this instead |
|---|---|---|
| Puffery about significance | "plays a pivotal role in", "marks a shift in", "setting the stage for" | State the fact and stop |
| Trailing -ing analysis clause | "..., highlighting its value", "..., ensuring smooth playback" | End the sentence at the fact |
| Vague connection | "associated with better battery life" | Say the relation: "lasts 2 hours longer than" |
| Weasel attribution | "experts say", "many users report" | Name who, or delete |
| Contrast formula | "not just a laptop, but a workstation", "It's not X, it's Y" | Say what it is |
| Avoiding is and has | "serves as", "stands as", "functions as" | is, are, has |
| Hedging about information | "based on available information", "it's important to note" | Say what you know; leave out what you do not |
| Summary ending | "In conclusion,", "Overall," repeating the text | End on the last useful fact |
| "Despite challenges" ending | "Despite its high price, it faces challenges" | Put the drawback where the reader needs it |
| Directory padding | "listings identify the brand as" | Keep only facts the reader can use |

Four more patterns need a reader, not a script:
- **The reflexive three.** "Fast, reliable and versatile" is a rhythm, not a description. Three real specs are fine.
- **A new name in every sentence.** The X1, then "this powerhouse", then "the machine". Pick one.
- **A first line that defines the topic.** "Best laptops refers to..." Answer the question first.
- **Every sentence the same length.** Mix short with long. Weak evidence on its own.

## What good text does
- Uses use, show, has, is, lasts, weighs, costs.
- Gives the number: "weighs 1.2 kg", not "ultra-portable".
- Commits when the facts support it: "the only model here with 2 Thunderbolt ports".

## What is not a sign
- One watched word in a plain text.
- Correct grammar, a formal tone, or plain prose.
- "Also" and "however" used now and then.
- A product or company name that contains a watched word.
- Three items that are real and different: "16 GB RAM, 1 TB SSD and a 165 Hz screen".
