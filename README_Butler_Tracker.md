# Butler WBB Alumni Tracker (live-source edition)

The **2025–26 Butler Community College women’s roster** is the starting cohort. The dashboard contains sourced transfer destinations, player season averages where verified, and last individually verified game lines. It never treats missing data as zero.

## Run locally (Windows)
1. Install Python 3.11+ from python.org, checking **Add Python to PATH**.
2. Put `app.py`, `butler_roster_seed.json`, and `requirements.txt` in the same folder.
3. Open Terminal or Command Prompt in that folder.
4. Run `py -m pip install -r requirements.txt`.
5. Run `py -m streamlit run app.py`.
6. Open the local URL displayed in Terminal (usually http://localhost:8501).
7. Click **Refresh from sources**. Allow approximately one minute for sources to respond.

## Publish to a website you can open anytime
1. Create a GitHub repository with these **three files** at its root.
2. Sign in to https://share.streamlit.io/ and select **Create app**.
3. Choose your repository, branch and `app.py` as the entrypoint; deploy.
4. Keep the resulting hosted URL as a bookmark. Use the dashboard’s **Refresh** button when you open it.

## Important limitations
- Refresh is **best effort**, using public website pages and ESPN’s unofficial public stats endpoint. They may block automated requests or alter their structure. Failed pulls retain the previously verified research snapshot with a status warning. An app refresh does not guarantee every player stat is current.
- The 2026–27 school for five players has not been verified. The app does not guess transfers from search results. Fill these by **Edit this player** after checking a school's roster.
- The latest verified player game can differ from the team's most recent game. Always open the linked box score when accuracy matters.
- Manual edits live in the current running app session. **Download CSV** before closing, so changes are not lost. The initial seed remains the original research snapshot.
- The app is not affiliated with Butler CC, ESPN, NJCAA or the destination schools.

## Starting data sources
- Butler 2025–26 roster: https://www.butlergrizzlies.com/sports/wbkb/2025-26/roster
- Butler 2026–27 roster: https://butlergrizzlies.com/sports/wbkb/2026-27/roster
- Each researched player includes a linked school and/or box-score source in the dashboard.
