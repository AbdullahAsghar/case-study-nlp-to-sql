# Case Study Analytics Assistant

A locally hosted Streamlit app that lets a business user ask questions in
plain English, translates them to SQL using the Claude API, executes them
read-only against the case study SQLite database, and returns a grounded,
traceable answer.

## Project structure

streamlit_nlp_to_sql/
app.py - Streamlit UI, main entry point
claude_client.py - Claude API calls: NL to SQL, and result to explanation
db_utils.py - SQL safety validator and read-only query execution
schema_context.py - schema description fed to the model for grounding
example_questions.py - guided example questions shown in the sidebar
requirements.txt
.env.example
case_study.db - SQLite database (not committed, see Setup)
validation/
test_questions.md - required validation question set and results


## Setup

### 1. Install dependencies
Create and activate a virtual environment, then:

pip install -r requirements.txt


### 2. Get the database in place
This app reuses the same case_study.db built during the data preparation
phase (see the separate casestudy_pipeline repository/folder). Copy that
file into this project folder as case_study.db.

### 3. Add an Anthropic API key
Copy .env.example to .env, then open it and paste in a real API key from
console.anthropic.com. The .env file is excluded from version control by
.gitignore and should never be committed.

### 4. Run it

streamlit run app.py

This opens the app in a browser, typically at localhost:8501.

## How it works
Every answer shows: the generated SQL in a collapsible section, any
assumptions the model made, the result as a table plus a simple chart or
KPI card when the shape supports one, a grounded plain language summary,
and a traceability line showing which tables were used, how many rows
came back, and query time. Ambiguous questions get a clarifying question
instead of a guess. Questions the data cannot answer get a plain
statement saying so, instead of an invented answer.

## Safety architecture
Three independent layers protect against any write to the database:
1. Prompt level instruction telling Claude to only ever produce a single
   SELECT statement, and to refuse anything asking to modify data.
2. A statement validator in db_utils.py that rejects anything which is
   not a single SELECT or WITH...SELECT statement, blocks a keyword
   denylist covering INSERT, UPDATE, DELETE, DROP, ALTER, CREATE,
   ATTACH, PRAGMA and similar, and rejects multiple stacked statements.
3. The database connection itself is opened in SQLite read-only mode
   (file:case_study.db?mode=ro), which blocks writes at the driver
   level regardless of what SQL text reaches it. This was tested
   directly during development: a raw DELETE statement sent straight to
   this connection, bypassing the validator entirely, still failed with
   an attempt to write a readonly database error.

## AI usage
This project was built with assistance from Claude, Anthropic AI
assistant, used throughout for:
- Guiding the data quality audit and the SQL transformation pipeline
  (raw tables, reference crosswalk tables, clean views) built during the
  earlier data preparation phase of this case study.
- Drafting the structure and code for this Streamlit application,
  including the schema context, the SQL safety validator, the Claude API
  integration, and the main UI.
- Helping design and reason through the safety validator test cases used
  during development to confirm the read-only guarantees actually hold.

All code was reviewed, run, and tested locally before being treated as
reliable, consistent with the case study accountability requirements.
The Claude API calls themselves (SQL generation and result explanation)
were tested live against the running application with a real API key
during development.

## Known limitations
- CAC style questions approximate cost per acquisition, since paid media
  spend is not joined to orders at the individual order level.
- Paid media, web analytics, and order revenue are intentionally not
  reconciled to a single number, since they represent different scopes
  by design in the source data. Questions comparing them directly should
  receive an explanation of that scope difference rather than a merged
  figure.
- 244 customer records are flagged as likely duplicates sharing an
  email address. The model is instructed to use a deduplicated identity
  only when a question specifically asks for unique or deduplicated
  customers.
- Query results are capped at 500 rows; the UI notes when a result was
  truncated.
- Dollar amounts in the grounded explanation text needed an escape fix
  for the dollar sign character, since Streamlit markdown rendering
  otherwise interprets dollar signs as the start of a math expression.
- This prototype treats each question independently. If the assistant
  asks a clarifying question, the next message is treated as a new
  question rather than a direct answer to that clarification.

## Validation
See validation/test_questions.md for the required test question set
covering straightforward, multi-table, ambiguous, unsupported, and
unsafe categories, along with recorded results.
