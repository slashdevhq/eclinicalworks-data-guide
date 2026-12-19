# Suggest a change

Corrections are welcome, including from eClinicalWorks.

Open an issue with:

1. What should change
2. A link to a **public** page that shows it

**Please don't post:**

- Patient data, even with the names removed
- Screenshots of your EHR
- Customer-only manuals, or anything marked confidential
- Logins, API keys or practice codes

## Changing the example

It uses only Python's standard library. Run the tests before you open a pull request:

```bash
python3 -m unittest discover -s example
```

If you change `example/make_data.py`, run it and commit the new demo files too.

Git ignores every file that isn't part of the guide, so a real export can't slip in. If you add a file, list it in `.gitignore`.
