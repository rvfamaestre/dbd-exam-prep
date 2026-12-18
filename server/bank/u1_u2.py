from .common import q, choice, TODAY_NOTE

EXERCISES = [
    q(id="U1-01", unit=1, topic="NULL and three-valued logic", level="basic", dataset="voltia",
      title="Customers without an email",
      statement="""
        Some customers never gave an email address. List them so the call centre can phone them.
        """,
      columns=["code", "name"], order="By `code`.", order_keys=[0],
      solution="SELECT c.code, c.name\nFROM customer c\nWHERE c.email IS NULL\nORDER BY c.code;",
      wrong=[{"sql": "SELECT c.code, c.name FROM customer c WHERE c.email = NULL ORDER BY c.code",
              "feedback": "`email = NULL` is never true: any comparison with NULL gives NULL (unknown), "
                          "and WHERE keeps only rows where the condition is true. Use the operator made for NULL."},
             {"sql": "SELECT c.code, c.name FROM customer c WHERE c.email = '' ORDER BY c.code",
              "feedback": "An empty string is a value. A missing email is NULL, which is not the same thing."}],
      hints=["A missing value in SQL is not a value you can compare with `=`.",
             "Comparisons with NULL return unknown, and WHERE drops unknown rows.",
             "Use `IS NULL`."],
      explanation="`IS NULL` is the only test that is true for a missing value. `= NULL` evaluates to unknown for every row.",
      mistakes=["Writing `= NULL` (returns no rows).", "Testing for the empty string `''`."],
      ref="Unit 1 — NULL and three-valued logic; reference sheet: Conditions"),

    q(id="U1-02", unit=1, topic="NULL and three-valued logic", level="intermediate", dataset="voltia",
      title="Customers who do not use Gmail",
      statement="""
        Marketing wants every customer whose email is **not** a Gmail address (`@gmail.com`).
        Emails may be stored in any mix of upper and lower case. A customer with no email on file
        also counts as "not Gmail" and must appear.
        """,
      columns=["code", "name", "email"],
      order="By `email` descending, with customers without an email at the very end.",
      order_keys=[2],
      solution="SELECT c.code, c.name, c.email\nFROM customer c\nWHERE c.email IS NULL\n   OR lower(c.email) NOT LIKE '%@gmail.com'\nORDER BY c.email DESC NULLS LAST;",
      alternatives=["SELECT c.code, c.name, c.email FROM customer c WHERE c.email NOT ILIKE '%@gmail.com' OR c.email IS NULL ORDER BY c.email DESC NULLS LAST",
                    "SELECT c.code, c.name, c.email FROM customer c WHERE coalesce(c.email, '') NOT ILIKE '%@gmail.com' ORDER BY c.email DESC NULLS LAST"],
      wrong=[{"sql": "SELECT c.code, c.name, c.email FROM customer c WHERE lower(c.email) NOT LIKE '%@gmail.com' ORDER BY c.email DESC NULLS LAST",
              "feedback": "Customers without an email are missing. `NULL NOT LIKE '...'` is unknown, not true, so WHERE drops them."},
             {"sql": "SELECT c.code, c.name, c.email FROM customer c WHERE c.email IS NULL OR c.email NOT LIKE '%@gmail.com' ORDER BY c.email DESC NULLS LAST",
              "feedback": "Gmail addresses written in capitals slip through. LIKE is case-sensitive."},
             {"sql": "SELECT c.code, c.name, c.email FROM customer c WHERE c.email IS NULL OR lower(c.email) NOT LIKE '%gmail%' ORDER BY c.email DESC NULLS LAST",
              "feedback": "`%gmail%` also excludes addresses like `@gmail.es`, which are not `@gmail.com`."}],
      hints=["Two separate problems: letter case, and customers with no email.",
             "A condition on a NULL email is unknown, so those customers disappear unless you ask for them explicitly.",
             "Combine `IS NULL` with `OR`, and compare a lower-cased email (or use ILIKE). Sort with `DESC NULLS LAST`."],
      explanation="`NOT LIKE` on NULL is unknown, so the NULL case must be added with `OR c.email IS NULL`. "
                  "In descending order PostgreSQL puts NULLs first by default, hence `NULLS LAST`.",
      mistakes=["Forgetting the NULL emails.", "Case-sensitive LIKE.", "Forgetting that DESC puts NULLs first."],
      ref="Unit 2 — pattern matching, NULLS FIRST/LAST; Unit 1 — three-valued logic"),

    q(id="U2-01", unit=2, topic="Filtering and ordering", level="basic", dataset="voltia",
      title="Open stations by price",
      statement="List the stations that are still open (they have no closing date).",
      columns=["code", "name", "price_per_kwh"], order="Most expensive first; ties by `code`.",
      order_keys=[2, 0],
      solution="SELECT s.code, s.name, s.price_per_kwh\nFROM station s\nWHERE s.closed_on IS NULL\nORDER BY s.price_per_kwh DESC, s.code;",
      wrong=[{"sql": "SELECT s.code, s.name, s.price_per_kwh FROM station s ORDER BY s.price_per_kwh DESC, s.code",
              "feedback": "Closed stations are included. A station is open when it has no closing date."}],
      hints=["Which column tells you a station has closed?", "An open station has nothing in `closed_on`.",
             "`WHERE s.closed_on IS NULL`, then `ORDER BY ... DESC`."],
      explanation="Open means `closed_on IS NULL`.", ref="Unit 2 — WHERE, ORDER BY"),

    q(id="U2-02", unit=2, topic="Pattern matching", level="basic", dataset="voltia",
      title="Stations with 'park' in the name",
      statement="Find the stations whose name contains the word *park*, in any capitalisation.",
      columns=["code", "name"], order="By `code`.", order_keys=[0],
      solution="SELECT s.code, s.name\nFROM station s\nWHERE s.name ILIKE '%park%'\nORDER BY s.code;",
      alternatives=["SELECT s.code, s.name FROM station s WHERE lower(s.name) LIKE '%park%' ORDER BY s.code"],
      wrong=[{"sql": "SELECT s.code, s.name FROM station s WHERE s.name LIKE '%park%' ORDER BY s.code",
              "feedback": "`LIKE` is case-sensitive, so 'Park' and 'PARK' are missed."},
             {"sql": "SELECT s.code, s.name FROM station s WHERE s.name ILIKE 'park%' ORDER BY s.code",
              "feedback": "The pattern only matches names that start with 'park'. The word can be anywhere."}],
      hints=["The word can appear anywhere and in any case.", "`%` matches any sequence of characters.",
             "`ILIKE '%park%'`."],
      explanation="ILIKE ignores case; the `%` on both sides allows the word anywhere.", ref="Unit 2 — LIKE / ILIKE"),

    q(id="U2-03", unit=2, topic="CASE expressions", level="intermediate", dataset="voltia",
      title="Price bands",
      statement="""
        For every open station, show its price and a price band:
        - `cheap` below 0.40 €/kWh,
        - `standard` from 0.40 up to (but not including) 0.55,
        - `premium` otherwise.
        """,
      columns=["code", "price_per_kwh", "band"], order="Most expensive first; ties by `code`.", order_keys=[1, 0],
      solution="SELECT s.code, s.price_per_kwh,\n       CASE WHEN s.price_per_kwh < 0.40 THEN 'cheap'\n            WHEN s.price_per_kwh < 0.55 THEN 'standard'\n            ELSE 'premium' END AS band\nFROM station s\nWHERE s.closed_on IS NULL\nORDER BY s.price_per_kwh DESC, s.code;",
      wrong=[{"sql": "SELECT s.code, s.price_per_kwh, CASE WHEN s.price_per_kwh < 0.40 THEN 'cheap' WHEN s.price_per_kwh <= 0.55 THEN 'standard' ELSE 'premium' END AS band FROM station s WHERE s.closed_on IS NULL ORDER BY s.price_per_kwh DESC, s.code",
              "feedback": "A station at exactly 0.55 is premium: 'standard' stops before 0.55. Check your boundary."},
             {"sql": "SELECT s.code, s.price_per_kwh, CASE WHEN s.price_per_kwh < 0.55 THEN 'standard' WHEN s.price_per_kwh < 0.40 THEN 'cheap' ELSE 'premium' END AS band FROM station s WHERE s.closed_on IS NULL ORDER BY s.price_per_kwh DESC, s.code",
              "feedback": "No station is labelled 'cheap'. CASE takes the first branch that matches, so the order of the WHEN branches matters."}],
      hints=["CASE evaluates its branches from top to bottom.", "Put the most restrictive test first; the boundary 0.55 belongs to 'premium'.",
             "`CASE WHEN p < 0.40 THEN ... WHEN p < 0.55 THEN ... ELSE ... END`."],
      explanation="CASE returns the first matching branch, so ordering the thresholds from low to high makes each later branch implicitly 'at least the previous threshold'.",
      ref="Unit 2 — CASE"),

    q(id="U2-04", unit=2, topic="Dates and timestamps", level="intermediate", dataset="voltia",
      title="Sessions started in March 2026",
      statement="""
        List the **finished** charging sessions that started in March 2026 (UTC).
        Show when each started, how long it lasted (`ended_at − started_at`) and the energy delivered.
        """,
      columns=["started_at", "duration", "energy_kwh"], order="Longest first; ties by `started_at`.", order_keys=[1, 0],
      solution="SELECT cs.started_at, cs.ended_at - cs.started_at AS duration, cs.energy_kwh\nFROM charging_session cs\nWHERE cs.started_at >= TIMESTAMPTZ '2026-03-01 00:00+00'\n  AND cs.started_at <  TIMESTAMPTZ '2026-04-01 00:00+00'\n  AND cs.ended_at IS NOT NULL\nORDER BY duration DESC, cs.started_at;",
      alternatives=["SELECT cs.started_at, cs.ended_at - cs.started_at AS duration, cs.energy_kwh FROM charging_session cs WHERE date_trunc('month', cs.started_at) = TIMESTAMPTZ '2026-03-01 00:00+00' AND cs.ended_at IS NOT NULL ORDER BY 2 DESC, 1"],
      wrong=[{"sql": "SELECT cs.started_at, cs.ended_at - cs.started_at AS duration, cs.energy_kwh FROM charging_session cs WHERE cs.started_at BETWEEN TIMESTAMPTZ '2026-03-01 00:00+00' AND TIMESTAMPTZ '2026-03-31 00:00+00' AND cs.ended_at IS NOT NULL ORDER BY duration DESC, cs.started_at",
              "feedback": "Sessions on 31 March after midnight are lost. With timestamps, `BETWEEN ... '2026-03-31'` stops at 00:00 on the 31st. Use a half-open range: `>= 1 March AND < 1 April`."},
             {"sql": "SELECT cs.started_at, cs.ended_at - cs.started_at AS duration, cs.energy_kwh FROM charging_session cs WHERE cs.started_at BETWEEN TIMESTAMPTZ '2026-03-01 00:00+00' AND TIMESTAMPTZ '2026-04-01 00:00+00' AND cs.ended_at IS NOT NULL ORDER BY duration DESC, cs.started_at",
              "feedback": "A session starting exactly at 00:00 on 1 April is included. BETWEEN includes both ends."},
             {"sql": "SELECT cs.started_at, cs.ended_at - cs.started_at AS duration, cs.energy_kwh FROM charging_session cs WHERE cs.started_at >= TIMESTAMPTZ '2026-03-01 00:00+00' AND cs.started_at < TIMESTAMPTZ '2026-04-01 00:00+00' ORDER BY duration DESC, cs.started_at",
              "feedback": "Sessions still in progress are included. Only finished sessions count."}],
      hints=["Two conditions: the month, and 'finished'.", "With timestamps, write the month as a half-open interval so no instant is lost or counted twice.",
             "`started_at >= '2026-03-01 00:00+00' AND started_at < '2026-04-01 00:00+00' AND ended_at IS NOT NULL`."],
      explanation="A half-open range `[1 March, 1 April)` covers every instant of March exactly once. Subtracting two timestamptz values gives an interval.",
      mistakes=["BETWEEN with an end date of 31 March (stops at midnight).", "Forgetting that open sessions have no end."],
      ref="Unit 2 — dates and timestamps"),

    q(id="U2-05", unit=2, topic="LIMIT and OFFSET", level="intermediate", dataset="voltia",
      title="The second page of long sessions",
      statement="""
        A screen shows finished sessions two at a time, the longest first (ties by `started_at`).
        Return the **second page**: the third and fourth longest finished sessions of all time.
        """,
      columns=["started_at", "duration"], order="Longest first; ties by `started_at`.", order_keys=[1, 0],
      solution="SELECT cs.started_at, cs.ended_at - cs.started_at AS duration\nFROM charging_session cs\nWHERE cs.ended_at IS NOT NULL\nORDER BY duration DESC, cs.started_at\nLIMIT 2 OFFSET 2;",
      wrong=[{"sql": "SELECT cs.started_at, cs.ended_at - cs.started_at AS duration FROM charging_session cs WHERE cs.ended_at IS NOT NULL ORDER BY duration DESC, cs.started_at LIMIT 2 OFFSET 4",
              "feedback": "OFFSET counts rows to skip, not pages. Page 2 of size 2 skips 2 rows."},
             {"sql": "SELECT cs.started_at, cs.ended_at - cs.started_at AS duration FROM charging_session cs WHERE cs.ended_at IS NOT NULL ORDER BY duration, cs.started_at LIMIT 2 OFFSET 2",
              "feedback": "The order is ascending. The longest sessions come first, so sort by duration descending."},
             {"sql": "SELECT cs.started_at, cs.ended_at - cs.started_at AS duration FROM charging_session cs ORDER BY duration DESC, cs.started_at LIMIT 2 OFFSET 2",
              "feedback": "In descending order NULL comes first, so open sessions (no duration) take the first places. Only finished sessions count."}],
      hints=["OFFSET skips rows before LIMIT takes them.", "Page n of size k skips (n − 1) × k rows.", "`LIMIT 2 OFFSET 2` after a deterministic ORDER BY."],
      explanation="Without a total order, pages can overlap or skip rows. The tie-breaker makes the order deterministic.",
      ref="Unit 2 — LIMIT / OFFSET"),

    q(id="U2-06", unit=2, topic="NULL and three-valued logic", level="exam", dataset="voltia",
      title="Fix the closed-station filter",
      statement="""
        A colleague wants every station **except** the ones closed on 31 December 2025. They wrote:

        ```sql
        SELECT s.code FROM station s WHERE s.closed_on <> DATE '2025-12-31';
        ```

        It returns a single row. Rewrite it so it returns what was meant.
        """,
      columns=["code"], order="By `code`.", order_keys=[0],
      solution="SELECT s.code\nFROM station s\nWHERE s.closed_on IS DISTINCT FROM DATE '2025-12-31'\nORDER BY s.code;",
      alternatives=["SELECT s.code FROM station s WHERE s.closed_on <> DATE '2025-12-31' OR s.closed_on IS NULL ORDER BY s.code"],
      wrong=[{"sql": "SELECT s.code FROM station s WHERE s.closed_on <> DATE '2025-12-31' ORDER BY s.code",
              "feedback": "This is the original query: open stations have NULL in `closed_on`, and `NULL <> date` is unknown."}],
      hints=["Why are open stations missing?", "`<>` with NULL is unknown, not true.",
             "Add the NULL case, or use `IS DISTINCT FROM`."],
      explanation="`IS DISTINCT FROM` treats NULL as a comparable value, so open stations count as different from 31 December.",
      ref="Unit 1 — three-valued logic; reference sheet: IS DISTINCT FROM"),

    q(id="U2-07", unit=2, topic="Dates and timestamps", level="basic", dataset="voltia",
      title="Sessions that started on 1 March",
      statement="List the sessions (finished or not) that started on 1 March 2026, UTC, at any time of day.",
      columns=["started_at", "energy_kwh"], order="By `started_at`.", order_keys=[0],
      solution="SELECT cs.started_at, cs.energy_kwh\nFROM charging_session cs\nWHERE cs.started_at >= TIMESTAMPTZ '2026-03-01 00:00+00'\n  AND cs.started_at <  TIMESTAMPTZ '2026-03-02 00:00+00'\nORDER BY cs.started_at;",
      alternatives=["SELECT cs.started_at, cs.energy_kwh FROM charging_session cs WHERE cs.started_at::date = DATE '2026-03-01' ORDER BY cs.started_at"],
      wrong=[{"sql": "SELECT cs.started_at, cs.energy_kwh FROM charging_session cs WHERE cs.started_at = TIMESTAMPTZ '2026-03-01 00:00+00' ORDER BY cs.started_at",
              "feedback": "Comparing a timestamp with a date literal compares with midnight only. A day is a range of instants."},
             {"sql": "SELECT cs.started_at, cs.energy_kwh FROM charging_session cs WHERE cs.ended_at >= TIMESTAMPTZ '2026-03-01 00:00+00' AND cs.ended_at < TIMESTAMPTZ '2026-03-02 00:00+00' ORDER BY cs.started_at",
              "feedback": "That filters by when the session ended, not when it started."}],
      hints=["A timestamptz is an instant, not a day.", "A day is every instant from its midnight up to the next midnight.",
             "Half-open range, or cast to date (`::date`) — the cast works here because the server's time zone is UTC."],
      explanation="`started_at::date` uses the session time zone (UTC here). The half-open range is safer and can use an index.",
      ref="Unit 2 — dates and timestamps"),

    q(id="U2-08", unit=2, topic="DISTINCT", level="basic", dataset="rental",
      title="Brands in the catalogue",
      statement="List each brand in the model catalogue once.",
      columns=["brand"], order="Alphabetical.", order_keys=[0],
      solution="SELECT DISTINCT m.brand\nFROM model m\nORDER BY m.brand;",
      alternatives=["SELECT m.brand FROM model m GROUP BY m.brand ORDER BY m.brand"],
      wrong=[{"sql": "SELECT m.brand FROM model m ORDER BY m.brand", "feedback": "Brands with several models appear more than once."}],
      hints=["Several models share a brand.", "Remove duplicate result rows.", "`SELECT DISTINCT`."],
      explanation="DISTINCT compares whole result rows and keeps one of each.", ref="Unit 2 — DISTINCT"),

    q(id="U2-09", unit=2, topic="Type conversions", level="intermediate", dataset="rental",
      title="Model weights for the website",
      statement="""
        The website shows each model's weight as text, like `14.5 kg`. When the weight is unknown it must
        show `unknown` instead.
        """,
      columns=["code", "weight"], order="By `code`.", order_keys=[0],
      solution="SELECT m.code, coalesce(m.weight_kg::text || ' kg', 'unknown') AS weight\nFROM model m\nORDER BY m.code;",
      alternatives=["SELECT m.code, CASE WHEN m.weight_kg IS NULL THEN 'unknown' ELSE CAST(m.weight_kg AS text) || ' kg' END AS weight FROM model m ORDER BY m.code"],
      wrong=[{"sql": "SELECT m.code, concat(m.weight_kg, ' kg') AS weight FROM model m ORDER BY m.code",
              "feedback": "`concat` treats NULL as an empty string, so unknown weights show ' kg' instead of 'unknown'."},
             {"sql": "SELECT m.code, m.weight_kg::text || ' kg' AS weight FROM model m ORDER BY m.code",
              "feedback": "Unknown weights come out as NULL: `||` with NULL gives NULL. Replace it."}],
      hints=["What does `NULL || ' kg'` return?", "The concatenation is NULL exactly when the weight is unknown.",
             "`coalesce(weight_kg::text || ' kg', 'unknown')`."],
      explanation="`||` propagates NULL, which is useful here: coalesce replaces the NULL result.",
      ref="Unit 2 — type conversions, coalesce"),

    q(id="U2-10", unit=2, topic="Dates and timestamps", level="intermediate", dataset="plant",
      title="How old is each machine?",
      statement=f"""
        For each machine still in service, show its age in **whole years** on today's date.
        {TODAY_NOTE}
        """,
      columns=["code", "commissioned_on", "years"], order="Oldest first; ties by `code`.", order_keys=[1, 0],
      solution="SELECT m.code, m.commissioned_on,\n       extract(year FROM age(DATE '2026-10-30', m.commissioned_on))::int AS years\nFROM machine m\nWHERE m.decommissioned_on IS NULL\nORDER BY m.commissioned_on, m.code;",
      wrong=[{"sql": "SELECT m.code, m.commissioned_on, 2026 - extract(year FROM m.commissioned_on)::int AS years FROM machine m WHERE m.decommissioned_on IS NULL ORDER BY m.commissioned_on, m.code",
              "feedback": "Subtracting the years counts a birthday that has not happened yet this year. Use age() and take its years."},
             {"sql": "SELECT m.code, m.commissioned_on, ((DATE '2026-10-30' - m.commissioned_on) / 365) AS years FROM machine m WHERE m.decommissioned_on IS NULL ORDER BY m.commissioned_on, m.code",
              "feedback": "Dividing days by 365 ignores leap years and can be off by one near the anniversary."}],
      hints=["Year subtraction ignores whether the anniversary has passed.", "`age(a, b)` returns an interval in years, months and days.",
             "`extract(year FROM age(DATE '2026-10-30', commissioned_on))`."],
      explanation="age() computes calendar differences correctly; extract(year ...) gives the whole years.",
      ref="Unit 2 — age(), extract()"),
]
