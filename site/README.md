# Showcase website

A plain web page that shows two recorded agent runs, with a button that starts a
live one. It has no build step and no packages. The button calls the Showcase
server's one public endpoint (`backend/app/live_demo.py`), so no key is on the page.

- `index.html`: the words and the diagram
- `style.css`: how it looks
- `script.js`: turns each run, recorded or live, into the rows on the page
- `images/`: the Eric AI logo and icon, and the robot icon for the browser tab
- `recordings/`: the two runs, copied from `backend/demo/recordings`

To see it on your computer, run this from the repo folder and open
http://localhost:4000:

    python3 -m http.server 4000 --directory site

To publish a new recording, copy it over and read it before you commit:

    cp backend/demo/recordings/*.json site/recordings/

To put the page online, run this from the repo folder on an up to date `master`:

    npx firebase-tools@15.40.0 deploy --only hosting

`firebase.json` says which folder and site to use, and `.firebaserc` says which
Google Cloud project. Neither one touches the Eric AI website.
