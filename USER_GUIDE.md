# How to translate and upload your work

[Español](USER_GUIDE.es.md)

## Start the server

Open a terminal in the project folder and run:

```bash
.venv/bin/python run.py
```

This setup supports Linux and Python 3.12 or later. Windows and macOS have not been validated. For the first run, set up the environment and start the server with:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install --require-hashes -r requirements.txt
.venv/bin/python run.py
```

Leave that terminal open and visit **http://127.0.0.1:8765** in your browser. To stop the server, press **Ctrl+C** in the terminal.

## Prepare your language glossary

The glossary records agreed terminology for your language: WCA roles, event names, formats, equipment and other recurring terms. The application uses it to guide generated proposals and flag terminology for review. Human review is still needed for meaning, grammar and context.

Once you have connected Weblate and selected your target language, review the glossary **before clicking Sync & Translate**:

1. Open **Configure glossary**. The window shows the default or personal catalog for the selected language. Reviewed defaults are currently included for **es-419**, **fr** and **fr-CA**. Other languages can start with a small catalog; a complete glossary is not required to begin using the tool. Any additional terminology downloaded from Weblate is saved in the session snapshot rather than listed in this window.
2. Search for important terms and check their reference translations against wording already used by your language team. Start with around 15–25 key terms covering WCA roles, event names, formats and equipment. Examples include Trainee Delegate, competition, event, attempt, solve, puzzle, scramble, time limit, cutoff, average, mean and scorecard. Each language needs its own reviewed translations.
3. Use **Add term** for missing entries. Enter the English term, the preferred translation and any useful usage note. Put variants on separate lines. Mark a translation as forbidden only when your team has explicitly agreed to avoid it; an alternative is not automatically wrong. Click **Save term** for each entry.
4. Save the glossary before creating a new session with **Sync & Translate**. If you edit it after a session has been created, synchronize again to use the updated glossary. Resuming an existing session keeps that session's original glossary.

If several people translate your language, agree on one shared reference with your language team. You can enter terms manually, or review a candidate prepared from your existing English/translated corpus using the [README's authoring prompt](README.md#language-glossaries). AI-generated candidates need a fluent speaker's review before adoption.

UI edits are personal to your local data folder. To contribute your team's reviewed glossary, click **Export glossary** and share the exported file with the tool maintainer for inclusion as a repository default. Another translator can load an agreed file using **Import glossary**, which replaces their complete configured catalog for that language; export a backup first. Changes to the local glossary are shared with Weblate through a separate manual process.

Personal catalogs take precedence over repository defaults, so review updates with your team when adopting a newer shared version. The [README](README.md#language-glossaries) documents the file format, validation and direct import.

## Translate from another language (for example fr → fr-CA)

If your language is adapted from another one rather than from English, choose it in **More options → Reference language** before syncing. The choice is remembered per target language, and the default **None** keeps the usual English workflow (fr-CA starts with French selected). Upload the reference language's translations to Weblate first: the sync downloads them read-only. Each entry then shows the reference text, with the words your glossary wants changed highlighted (for example *Petit-déjeuner → Déjeuner*). **Use … as proposals** copies the reference into the proposals so you only edit what differs; the diff is shown against the reference. AI and chat proposals also receive the reference; if one is not to your taste, **Use …** (shortcut U) puts the reference in the editor instead. Nothing is approved automatically.

## In the application

1. Choose **🇺🇸 EN** for English or **🇦🇷 ES** for Spanish. This changes the interface only.
2. Open **Connections**.
3. Sign in to [WCA Weblate](https://translate.worldcubeassociation.org/), click your user icon at the top right and open **Settings → API access** (**Developer settings** in newer versions). Copy your API token. Return to the application, paste it into **Weblate token** and click **Save**.
4. Click **Connect ChatGPT** and finish signing in. Return to the application and close **Connections** with **×**.
   Using Claude instead? Install [Claude Code](https://code.claude.com/docs), run `claude auth login` in a terminal with your Claude subscription, then choose **Claude Code · local** under **AI** in the application. Skip the ChatGPT button. If `ANTHROPIC_API_KEY` is set on your computer, usage is billed to that API key instead of your subscription.
   Want a free option? Run `pipx install libretranslate` once, then choose **Argos · LibreTranslate** under **AI**. The app starts LibreTranslate itself and stops it when you quit. The first use of each language downloads its model (150 to 400 MB); later uses work offline. Only if you run your own LibreTranslate server (for example with Docker), paste its address (such as `http://127.0.0.1:5000`) in **Connections** under **Argos · LibreTranslate** and click **Save**; a saved address is used instead of the local install until the app is restarted (set `LIBRETRANSLATE_URL` in `.env` to keep it). It has no glossary or context awareness and is weaker on short interface labels. There is no English model for Croatian, Kazakh, Mongolian, Welsh, Icelandic or Serbian. Regional variants such as `es_419` and `fr_CA` use the generic model, and each translated proposal says so. If the engine breaks an entry's placeholders, that entry keeps the English text with a note.
5. Choose the **Component** you want to work on: **Locales**, **Payload CMS** or **Regulations**.
6. Under **Target language**, choose the language you want to translate into. Wait for loading to finish. Before generating, [review your language glossary](#prepare-your-language-glossary).
7. Click **Sync & Translate**. If **Continue translation** appears, click it until the proposals are ready. If there is no pending work, you are done with this component.
8. Read the English source and each proposal. Click **Accept** if it is correct. To change it, click **Edit**, make your changes and click **Approve my edit**. Keep variables such as `%{name}` and `%s` intact. Review every plural form shown. **Reject** keeps the original translation; **Leave pending** skips the entry for now.
9. Click **Download translation**. If a check needs attention, click **Correct here**, fix the text and click **Save correction**. If a conflict appears in the review, choose which version to keep before trying again. Confirm any remaining warnings and that pending entries will be left out.
10. Click **Download file**. Remember where your browser saves it. Its name identifies the language and component: `<language>_<component>_reviewed.yaml`, `.json` or `.po`.

The completion reminder appears when you finish or explicitly reopen a review. It hides when you change component or language, start another sync, or dismiss it. After uploading in Weblate, click **I uploaded it** to close the reminder; this does not change your review decisions. Sync again to check the current remote state. A finished review restored when you open the application does not show the reminder automatically.

## In Weblate

11. Sign in to [WCA Weblate](https://translate.worldcubeassociation.org/). Open the **WCA project**, then the **same component and language** you chose in the application.
12. Click **Files → Upload translation** (sometimes **Upload**) and select the file you just downloaded.
13. Choose **Add as translation**. For Locales, you may choose **Add as suggestion** if you want someone to review it there and that option is available. **Do not choose Replace existing translation file.** If Weblate asks about overwriting existing translations, check the remote changes before overwriting them.
14. Confirm the upload. Read the result and check that your changed strings appear correctly. If the upload option is missing, ask your project administrator for permission.

**Never upload a file whose name starts with `DEMO_` or `SIMULATION_`: those are test files.**

## Fix Weblate checks

Weblate runs quality checks on every translation: spacing, final punctuation, tags, plurals, text left identical to the English, and others. A language can be fully translated and still show strings with failing checks. This workflow reviews only those strings, in any language.

1. Choose the **Component** and **Target language**, then click **Fix Weblate checks**. When Weblate reports it, the button shows how many strings fail a check. The application reads the failing checks from Weblate without changing anything there; this can take a minute.
2. Choose how to get proposals. **Review with automatic fixes (N)** needs no AI: most strings that fail only spacing, line-break or final-punctuation checks get a ready fix, and every other string keeps its translation for you to edit. **Fix the rest with AI** also asks the selected AI connection for a small change to the strings without an automatic fix. Argos cannot do this, because it only translates from English.
3. Each entry names its failing checks and links to the string in Weblate. Review it like any proposal: **Accept**, **Edit** or **Reject**.
4. To go faster, pick one check under **Show**. **Accept all automatic fixes (N)** then accepts, after one confirmation, the pending automatic fix of every string that fails only that check and has no other reason to be reviewed, such as a changed English text or a "needs review" flag. Each of them can still be changed afterwards.
5. When a check is a false alarm (a name spelled the same in both languages, an acronym in capitals), click **Not a problem**, or press the **N** key. The entry shows as rejected, and its translation stays as it is. Accepting or approving a text equal to the existing translation marks the string as not a problem in the same way. The string is not queued again for that check unless its translation changes, or you later change the text of that entry or leave it pending again, which withdraws the mark.
6. Click **Download translation**, then upload the downloaded file as described under **In Weblate**.
7. The application only reads from Weblate, so it cannot dismiss a check there. **To dismiss in Weblate** lists the strings you marked as not a problem in every component of the language, grouped by check, each with a direct link: open it and dismiss the check in Weblate. **Download this list** saves the list as a file. Click **Fix Weblate checks** again later to see what is left.

An automatic fix is offered only when the application is sure of the right text for your language. In French, a missing space before `;`, `!` or `?` becomes a narrow no-break space, and a missing space before `:` becomes a no-break space. Nothing is approved without your click.

## Check consistency

Over time the same English text or term can end up translated in several ways. **Check consistency** finds those cases in the translation that the open session downloaded and lets you choose one translation. Repeated texts are found in any language. Terms are matched as whole words, so in a language written without spaces between words, such as Japanese, Chinese or Thai, few terms are found.

1. Sync the component and language first, so that a session is open. Then click **Check consistency**.
2. The window lists three kinds of groups. **Same English text** holds identical English strings with different translations. **Glossary term** holds a term whose strings use a translation your glossary forbids. **Term found by the agent** is explained at the end of this section. Under each translation, **Strings** lists the strings that use it (the first 100 when there are more), so that you can judge each case: each one shows its context key, the English text, the translation and the developer comment when there is one, and **Strings next to it in the file** shows the two strings before and after it. Groups of the kind **Same English text** whose translations differ only by a grammatical ending (singular and plural, masculine and feminine) usually follow their context: they are listed only after you click **Show them** at the end of the list.
3. Tick a group to fix it and choose the **Translation to keep**. A glossary term starts with the translation your glossary prefers, when it has one, and for any term you can type another one. Each translation of a ticked group then shows its state: **Kept** in green, **Replaced** in red, **Left as it is** in grey. Untick a translation that is right where it is used, to leave it as it is: the English "New" can be a button ("Create") in one place and an adjective in another. For a replaced translation of a term, the field **Replace "…" with** sets the exact wording when the kept translation does not fit as it stands: where "monde" is kept, "mondial" may have to become "du monde". The line under that field shows what the first string that uses the replaced translation becomes. Each string of a replaced translation has its own tick: untick a string to leave that one string out. The translation your glossary prefers always shows as kept. **Other wording** stands for the strings that use none of the listed translations; tick it to review those strings by hand.
4. Click **Review the chosen groups**. The application downloads the translation again and prepares a review session holding only the strings that use a translation you chose to replace. Click **Review with automatic fixes (N)**. Where a replacement is possible, a string of a repeated text gets the kept translation as its proposal, and a string with a replaced term gets its own text with that term replaced. Any other string, such as one under **Other wording**, keeps its text for you to edit.
5. Review the proposals as usual. Under **Show**, the proposals for a repeated text can be accepted together. A replaced term is accepted one string at a time, because the words around it may have to agree with the new term.
6. If a string is right as it is, click **Not a problem**. The same choice will not queue that string again.
7. Click **Download translation**, then upload the downloaded file as described under **In Weblate**.

To find terms that are not in your glossary, open **Find more terms with your chat agent** in the window, paste the prompt into this project's chat and, when the agent has finished, click **Check again**. The application keeps only the agent's observations that it can confirm in the text. When you click **Review the chosen groups** with such a term ticked, the term is added to your glossary with the kept translation as preferred and the replaced ones as forbidden (except a replaced translation that is itself part of the kept one), so that proposals in later sessions follow your choice.
