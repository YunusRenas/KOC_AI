# KOÇ AI user guide (for coaches)

Turkish version: [koc.md](koc.md).

KOÇ AI is a football analytics app for coaches: player search and comparison, opponent analysis, a watchlist, and a
summary of changes (the briefing). It opens in a browser and works on a phone too.

## 1. Signing in and your password

1. Get the address (`https://<subdomain>.duckdns.org`), your **user name** and a **temporary password** from the admin.
2. Open the address, and on the sign-in page enter the user name and temporary password. You can choose Turkish or
   English at the top right; your choice is saved to your account.
3. On first sign-in you must set a new password. Choose one of your own, different from the temporary one.
4. If you forget your password, ask the admin for a new temporary password; you cannot reset it yourself.
5. A session ends after 30 days of not using the app; each use restarts the clock. On a shared computer press
   **Sign out** when you are done. To change your password use "Change your password" in the account section of the menu.

## 2. Choosing your team

If the app knows "your team", you see more (match predictions, changes in your squad).

- On the **Opponent analysis** page, pick your team in the **My team** box. It is saved to your account; to change
  it press **Change my team**.
- On the **Briefing** page, if no team is selected a **Pick your team** link appears.

## 3. Watchlist

Add players you want to follow. The list is yours only; other coaches cannot see it.

- Add a player to the watchlist from the player's page or from search results.
- Open **Watchlist** in the menu to see your list and remove players.
- The briefing summarises what changed for the players on this list.

## 4. Briefing

**Briefing** in the menu answers "what changed in the last 30 days" for the players on your watchlist and in your
squad: new injuries, returns from injury, extended injuries, and so on. New items are marked "New"; the menu shows the
unread count. The update runs by itself every morning; the last update time is shown at the top of the page. If you see
"some players are shown with older data", their data could not be fetched in the last round and will be fixed at the
next update.

Data is refreshed weekly (usually after the Saturday scan), so very recent developments can show up a few days late.

## 5. Assistant

The **Assistant** button at the top right (or `Ctrl+K`) opens a chat where you type questions. Examples:

- "Find a left back under 23 up to 5 million"
- "Compare Kerem Akturkoglu and Asensio"
- "Who is our next opponent?"

On a player or opponent page the assistant takes that page as context (a "Context" label; you can remove it). Under an
answer you can give feedback with **Good answer / Bad answer**; a short note is optional. The assistant can be wrong:
check an important number on the relevant page before you decide.

**Privacy note:** The questions you ask the assistant can be seen by the administrator and are used to improve the
assistant. This is also stated on the sign-in page and in the assistant window. Keep this in mind when you type
questions; do not write other people's private information. Your watchlist and team choice are tied to your account only.

## 6. If something goes wrong

If the page says it cannot reach the server, check your internet connection and wait a few seconds; the app retries
by itself. If it continues, tell the admin.
