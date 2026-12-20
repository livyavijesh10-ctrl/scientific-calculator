# Scientific Calculator
![Calculator screenshot](screenshot.png)

Full-stack calculator: browser frontend, Flask backend, SQLite database.

## Structure

    sci-calc/
      app.py            Flask API + safe expression evaluator + SQLite
      requirements.txt
      static/
        index.html      Keypad and history panel
        style.css
        app.js          Calls the API with fetch()
      calculator.db     Created automatically on first run

## Run

    pip install -r requirements.txt
    python app.py

Open http://127.0.0.1:5000

## API

| Method | Path                | Purpose                                         |
|--------|---------------------|-------------------------------------------------|
| POST   | /api/calculate      | `{expression, angle_mode}` -> result, saved     |
| GET    | /api/history        | Latest calculations (`?limit=50`)               |
| DELETE | /api/history/<id>   | Delete one entry                                |
| DELETE | /api/history        | Clear all history                               |

## Supported

+ - * / % ^ ( ), factorial (`5!`), constants `pi`, `e`, `tau`,
sin cos tan asin acos atan sinh cosh tanh, log (base 10), ln, sqrt, cbrt,
abs, exp, floor, ceil. DEG/RAD toggle. Enter evaluates, Esc clears.

Expressions are parsed with Python's `ast` and only whitelisted operations run,
so no `eval()` of user input.

## Notes

`app.py` starts with `debug=True` for local development. Turn it off and use a
production server (e.g. gunicorn) if you deploy it.
## What I learned
- Built the front end (HTML, CSS, JavaScript) step by step
- Connected the page to a Flask API using `fetch()`
- Fixed two bugs in the backend: tiny numbers showing as 0, and a crash on huge numbers
- Stored calculation history in a SQLite database

