"""Database design cases (written from scratch) and the practice exercises that use them.

Each case has:
- concepts: the business things a design must represent, with synonyms used to map them to the
  student's table and column names (the student can correct the mapping);
- checks: automatic checks run against the student's real schema (catalogue reads and probes that
  insert valid and invalid rows), plus 'manual' items that need judgement;
- reference: one correct design (not the only one), verified by verify_bank.py;
- rubric: a practice self-assessment list, in the spirit of the course's marking sheets.
"""

# ---------------------------------------------------------------- check helpers

def T(entity, why=None):
    return {"type": "table", "entity": entity, "label": f"There is a table for {entity.replace('_', ' ')}", "why": why}


def C(attr, label=None, why=None):
    return {"type": "column", "attr": attr, "label": label or f"{attr} is stored", "why": why}


def FK(frm, to, required=True, label=None, why=None):
    return {"type": "fk", "from": frm, "to": to, "required": required,
            "label": label or f"{frm.replace('_', ' ')} references {to.replace('_', ' ')}" + (" (mandatory)" if required else " (optional)"),
            "why": why}


def NN(attr, label, why=None):
    return {"type": "not_null", "attr": attr, "label": label, "why": why}


def NUL(attr, label, why=None):
    return {"type": "nullable", "attr": attr, "label": label, "why": why}


def PKP(entity, parent, label=None, why=None):
    return {"type": "pk_includes_parent", "entity": entity, "parent": parent,
            "label": label or f"The key of {entity.replace('_', ' ')} includes its {parent.replace('_', ' ')}", "why": why}


def UQ(entity, values, label, why=None, trust="auto"):
    return {"type": "unique", "entity": entity, "values": values, "label": label, "why": why, "trust": trust}


def UQS(entity, parent, values, label, why=None):
    return {"type": "unique_scoped", "entity": entity, "parent": parent, "values": values, "label": label, "why": why}


def REJ(entity, values, label, why=None):
    return {"type": "reject", "entity": entity, "values": values, "label": label, "why": why}


def ACC(entity, values, label, why=None):
    return {"type": "accept", "entity": entity, "values": values, "label": label, "why": why}


def ORD(entity, earlier, later, label, why=None):
    return {"type": "order_reject", "entity": entity, "earlier": earlier, "later": later, "label": label, "why": why}


def NOCOL(entity, pattern, label, why=None):
    return {"type": "no_column_like", "entity": entity, "pattern": pattern, "label": label, "why": why}


def MAN(label, why=None):
    return {"type": "manual", "label": label, "why": why, "trust": "manual"}


NAME = ["name", "full_name", "fullname"]
PHONE = ["phone", "phone_number", "telephone", "mobile"]
EMAIL = ["email", "e_mail", "mail", "email_address"]
DELIVERABLE = ("Write the complete `CREATE TABLE` script (PostgreSQL 18). Use `uuid` keys with `DEFAULT uuidv7()`, "
               "business identifiers as alternate keys, explicit `NOT NULL`, and `--` comments for every decision the "
               "tables cannot show, above all the rules your constraints cannot check. No rows, no queries.")

DESIGN_CASES = [
    # ================================================================ 1. library (mid-semester exam)
    {"id": "library", "title": "A town library run on paper", "level": "exam", "source": "Based on the mid-semester exam (Part 2)",
     "statement": """
       Pilar runs the public library of a small town. Everything is on paper and she wants a database. What she told you:

       - Each **member** has a plastic card with a printed number. The library also keeps the member's name and phone number.
       - There are two **kinds of card**: adult and child. The kind decides how many books a member may have at home at once,
         and for how many days (adult: 4 books, 21 days; child: 2 books, 14 days). Pilar changes these limits herself every
         summer and back in September. A change must **never move the due date of a book already out**: the due date is
         stamped on a slip when the book goes out.
       - A **title** is the work (name, author exactly as printed on the cover, and ISBN when it has one; old titles have none).
         A **copy** is a physical book of a title. Some titles have five copies, most have one.
       - Each copy has a number on its spine. Numbers restart at 1 for each title; two copies of the same title never share a number.
       - A **loan** is one copy going out to one member: which copy, who, when, the due date, and later the day it came back.
       - People ask: *is there a copy of this title on the shelf?* The answer must always agree with the loans.
       - Damaged copies are taken out of use but never disappear: keep the day, keep their loans, and keep their number
         (a new copy gets the next number).
       - Rules: nobody has more books at home than their card allows; a copy that is out cannot be lent again until it comes back;
         a book cannot come back before it went out. Say which of these your tables cannot check.
       - No fines, no reservations.
       """,
     "deliverable": DELIVERABLE,
     "concepts": {
         "member_category": {"synonyms": ["category", "card_kind", "card_type", "member_type", "card_category", "kind"],
                             "attrs": {"max_loans": {"synonyms": ["max_books", "loan_limit", "max_items", "books_allowed", "max_copies"]},
                                       "loan_days": {"synonyms": ["days", "loan_period", "period_days", "max_days", "loan_period_days"]}}},
         "member": {"synonyms": ["reader", "patron", "user", "library_member"],
                    "attrs": {"card_number": {"synonyms": ["card_no", "card", "card_num", "number"]},
                              "full_name": {"synonyms": NAME}, "phone": {"synonyms": PHONE}}},
         "title": {"synonyms": ["book", "work", "book_title"],
                   "attrs": {"isbn": {"synonyms": []}, "name": {"synonyms": ["title", "title_name"]}, "author": {"synonyms": ["writer"]}}},
         "copy": {"synonyms": ["book_copy", "item", "exemplar", "volume", "copies"],
                  "attrs": {"copy_number": {"synonyms": ["number", "spine_number", "sticker_number", "copy_no", "num"]},
                            "withdrawn_on": {"synonyms": ["withdrawn", "withdrawn_at", "out_of_use_on", "retired_on", "removed_on", "withdrawal_date"]}}},
         "loan": {"synonyms": ["lending", "borrowing", "checkout"],
                  "attrs": {"lent_at": {"synonyms": ["lent_on", "out_at", "loaned_at", "borrowed_at", "out_on", "loan_date", "borrowed_on"]},
                            "due_on": {"synonyms": ["due_date", "due", "due_at"]},
                            "returned_at": {"synonyms": ["returned_on", "return_date", "back_on", "returned", "returned_date"]}}},
     },
     "checks": [
         T("member"), T("member_category", "The limits belong to the kind of card, stored once per kind."), T("title"), T("copy"), T("loan"),
         UQ("member", {"card_number": "C-0001"}, "Two members cannot share a card number", "The card number identifies the member: an alternate key."),
         FK("member", "member_category", True, "Every member has a kind of card"),
         C("member_category.max_loans", "The kind of card stores how many books"), C("member_category.loan_days", "The kind of card stores for how many days"),
         NUL("title.isbn", "A title without an ISBN is allowed", "Old titles have none."),
         UQ("title", {"isbn": "978-84-376-0494-7"}, "Two titles cannot share an ISBN"),
         FK("copy", "title", True, "Every copy belongs to a title"),
         PKP("copy", "title", "The copy's key includes its title", "A copy is existential to its title: 'copy 3' means nothing until you say of what."),
         UQS("copy", "title", {"copy_number": 1}, "Copy numbers are unique within a title, and repeat across titles"),
         NUL("copy.withdrawn_on", "A copy in use has no withdrawal date"),
         NOCOL("copy", r"^(is_)?(deleted|active|withdrawn|available|on_shelf|lent|out|status)$", "No flag or status column on the copy",
               "'On the shelf' is derived from the loans; a stored status could disagree. A flag would lose the day of withdrawal."),
         FK("loan", "copy", True, "A loan names the copy (not just the title)"), FK("loan", "member", True, "A loan names the member"),
         NN("loan.due_on", "The due date is stored on the loan", "Copied when the book goes out, so later changes to the card limits do not move it."),
         NUL("loan.returned_at", "A loan still out has no return date"),
         ORD("loan", "lent_at", "returned_at", "A book cannot come back before it went out"),
         MAN("Comments say the tables cannot check 'no more books than the card allows' and 'a copy out cannot go out again'"),
     ],
     "reference": """-- ACTUAL. The kind of card and its two limits, stored once per kind. Pilar edits these rows.
CREATE TABLE member_category (
  id        uuid CONSTRAINT member_category_pk PRIMARY KEY DEFAULT uuidv7(),
  name      text NOT NULL CONSTRAINT member_category_name_u UNIQUE,
  max_loans integer NOT NULL CONSTRAINT member_category_max_loans_ck CHECK (max_loans > 0),
  loan_days integer NOT NULL CONSTRAINT member_category_loan_days_ck CHECK (loan_days > 0)
);

-- ACTUAL. The card number is printed on the card: an alternate key.
CREATE TABLE member (
  id          uuid CONSTRAINT member_pk PRIMARY KEY DEFAULT uuidv7(),
  card_number text NOT NULL CONSTRAINT member_card_number_uk UNIQUE,
  full_name   text NOT NULL,
  phone       text,
  category_id uuid NOT NULL CONSTRAINT member_category_id_fk REFERENCES member_category (id)
);

-- ACTUAL. The work, not the physical book. ISBN is optional (old titles) but unique when present.
CREATE TABLE title (
  id     uuid CONSTRAINT title_pk PRIMARY KEY DEFAULT uuidv7(),
  isbn   text CONSTRAINT title_isbn_uk UNIQUE,
  name   text NOT NULL,
  author text NOT NULL   -- as printed on the cover; nothing asked needs authors as entities
);

-- ACTUAL, EXISTENTIAL to its title: the title's key is part of the copy's key.
-- The spine number is unique within a title. withdrawn_on records the day the copy left use;
-- the row and its loans stay, and the number is never reused.
CREATE TABLE copy (
  title_id     uuid NOT NULL CONSTRAINT copy_title_id_fk REFERENCES title (id),
  id           uuid NOT NULL DEFAULT uuidv7(),
  copy_number  integer NOT NULL CONSTRAINT copy_copy_number_ck CHECK (copy_number > 0),
  withdrawn_on date,
  CONSTRAINT copy_pk PRIMARY KEY (title_id, id),
  CONSTRAINT copy_id_uk UNIQUE (id),
  CONSTRAINT copy_title_number_u UNIQUE (title_id, copy_number)
);

-- FACTUAL. One copy out to one member. due_on is COPIED (the date on the slip), so a change to
-- the card limits never moves it. returned_at stays empty until the book is back.
-- "On the shelf?" is derived: a copy not withdrawn with no loan lacking a return. Nothing stores it.
-- Not checkable by these constraints (they need other rows):
--   * a member may not have more open loans than the card allows;
--   * a copy that is out cannot be lent again until it is back.
-- Checkable here: not back before out (loan_returned_at_ck).
CREATE TABLE loan (
  id          uuid CONSTRAINT loan_pk PRIMARY KEY DEFAULT uuidv7(),
  title_id    uuid NOT NULL,
  copy_id     uuid NOT NULL,
  member_id   uuid NOT NULL CONSTRAINT loan_member_id_fk REFERENCES member (id),
  lent_at     timestamptz NOT NULL,
  due_on      date NOT NULL,
  returned_at timestamptz,
  CONSTRAINT loan_copy_fk FOREIGN KEY (title_id, copy_id) REFERENCES copy (title_id, id),
  CONSTRAINT loan_returned_at_ck CHECK (returned_at >= lent_at)
);""",
     "rubric": [
         "A member table with name and phone.", "The card number is stored and unique (an alternate key).",
         "The kind of card is a table of its own, with both limits stored once per kind.",
         "A loan keeps its own due date (copied), so changing the limits never moves it.",
         "A title table: name, author as printed, ISBN optional but unique.", "Copies are separate from titles.",
         "Each copy references its title.", "The copy number is unique within a title (not across the library).",
         "A loan references the copy (not only the title) and the member.", "Lent and returned times are stored; returned is empty until the book is back.",
         "'On the shelf' is not stored: it is derived from the loans and the withdrawal date.",
         "A withdrawn copy stays, with the day it was withdrawn and all its loans.",
         "The three rules are handled: 'not back before out' as a CHECK; the other two named in comments as not checkable.",
         "Every table has a primary key; references are foreign keys; compulsory links are NOT NULL.",
         "The copy's key includes its title (existential).",
     ],
     "explanation": "Titles and copies are different things; the copy is existential to its title. The loan is a fact that copies its due date. 'On the shelf' is derived, never stored. Two of the three rules need other rows, so they are named in comments.",
     "wrong_designs": [
         {"sql": "CREATE TABLE member (id uuid PRIMARY KEY DEFAULT uuidv7(), card_number text, full_name text NOT NULL, phone text, max_loans int, loan_days int);\nCREATE TABLE title (id uuid PRIMARY KEY DEFAULT uuidv7(), isbn text NOT NULL UNIQUE, name text, author text);\nCREATE TABLE copy (id uuid PRIMARY KEY DEFAULT uuidv7(), title_id uuid REFERENCES title(id), copy_number int UNIQUE, on_shelf boolean);\nCREATE TABLE loan (id uuid PRIMARY KEY DEFAULT uuidv7(), copy_id uuid REFERENCES copy(id), member_id uuid REFERENCES member(id), lent_at timestamptz, returned_at timestamptz);",
          "fails": ["Two members cannot share a card number", "A title without an ISBN is allowed", "The copy's key includes its title",
                    "Copy numbers are unique within a title, and repeat across titles", "No flag or status column on the copy",
                    "A book cannot come back before it went out"]},
     ]},

    # ================================================================ 2. gym
    {"id": "gym", "title": "A sports club with classes", "level": "intermediate",
     "statement": """
       Club Atlas, a sports club, wants a database for memberships and classes.

       - **Members** have a membership number printed on their card, a name, a birth date and, optionally, an email. Two members
         never share an email.
       - The club sells **plans** (for example *Basic*, *Unlimited*) with a monthly price. Prices go up every January, but a
         member keeps the **price agreed** when they subscribed until the subscription ends.
       - A **subscription** is one member on one plan from a start date; the end date is unknown until the member leaves.
         It cannot end before it starts.
       - The club runs **class types** (Spinning, Yoga, ...). Each **class session** is one occurrence: a class type, an
         **instructor** (employee code, name), a room, a start time and a capacity (at least 1).
       - Members **book** sessions. A member books a given session at most once. A booking can be cancelled; the club wants
         to keep cancelled bookings with the time of cancellation.
       - Rule: a session never has more active bookings than its capacity. Say whether your tables can check it.
       """,
     "deliverable": DELIVERABLE,
     "concepts": {
         "member": {"synonyms": ["client", "customer", "athlete", "user"],
                    "attrs": {"member_no": {"synonyms": ["membership_number", "member_number", "card_number", "number", "code"]},
                              "email": {"synonyms": EMAIL}, "birth_date": {"synonyms": ["born_on", "date_of_birth", "dob", "birthdate"]}}},
         "plan": {"synonyms": ["membership_plan", "tariff", "rate_plan"], "attrs": {"monthly_price": {"synonyms": ["price", "monthly_fee", "fee"]}}},
         "subscription": {"synonyms": ["membership", "enrolment", "enrollment", "contract", "member_plan"],
                          "attrs": {"starts_on": {"synonyms": ["start_date", "started_on", "from_date", "start_on", "starts"]},
                                    "ends_on": {"synonyms": ["end_date", "ended_on", "to_date", "end_on", "ends"]},
                                    "monthly_price": {"synonyms": ["price", "agreed_price", "monthly_fee", "fee", "price_agreed"]}}},
         "class_type": {"synonyms": ["activity", "discipline", "class_kind", "course"], "attrs": {}},
         "instructor": {"synonyms": ["trainer", "coach", "teacher", "staff"], "attrs": {"employee_code": {"synonyms": ["code", "employee_no", "staff_code"]}}},
         "class_session": {"synonyms": ["session", "class", "lesson", "class_occurrence"],
                           "attrs": {"capacity": {"synonyms": ["max_places", "places", "max_people", "spots"]},
                                     "starts_at": {"synonyms": ["start_time", "starts_on", "start_at", "scheduled_at"]}}},
         "booking": {"synonyms": ["reservation", "class_booking", "attendance"],
                     "attrs": {"cancelled_at": {"synonyms": ["cancelled_on", "canceled_at", "cancellation", "cancelled"]}}},
     },
     "checks": [
         T("member"), T("plan"), T("subscription"), T("class_type"), T("instructor"), T("class_session"), T("booking"),
         UQ("member", {"member_no": "A-1001"}, "Membership numbers are unique"),
         NUL("member.email", "Email is optional"), UQ("member", {"email": "x@club.es"}, "Two members cannot share an email"),
         FK("subscription", "member"), FK("subscription", "plan"),
         NN("subscription.monthly_price", "The subscription stores the agreed price", "Copied at subscription time so January's rise does not change it."),
         NUL("subscription.ends_on", "An open subscription has no end date"),
         ORD("subscription", "starts_on", "ends_on", "A subscription cannot end before it starts"),
         FK("class_session", "class_type"), FK("class_session", "instructor"),
         REJ("class_session", {"capacity": 0}, "A session with capacity 0 is refused"),
         FK("booking", "member"), FK("booking", "class_session"),
         UQ("booking", {}, "A member cannot book the same session twice", trust="partial"),
         NUL("booking.cancelled_at", "Active bookings have no cancellation time"),
         MAN("A comment says the capacity rule cannot be checked by a constraint (it counts other rows)"),
     ],
     "reference": """-- ACTUAL
CREATE TABLE member (
  id         uuid CONSTRAINT member_pk PRIMARY KEY DEFAULT uuidv7(),
  member_no  text NOT NULL CONSTRAINT member_member_no_uk UNIQUE,
  full_name  text NOT NULL,
  birth_date date NOT NULL,
  email      text CONSTRAINT member_email_u UNIQUE
);

-- ACTUAL: today's price list. The club updates these prices in January.
CREATE TABLE plan (
  id            uuid CONSTRAINT plan_pk PRIMARY KEY DEFAULT uuidv7(),
  name          text NOT NULL CONSTRAINT plan_name_uk UNIQUE,
  monthly_price numeric(8, 2) NOT NULL CONSTRAINT plan_monthly_price_ck CHECK (monthly_price >= 0)
);

-- FACTUAL with an appendix (ends_on). The agreed price is COPIED from the plan.
CREATE TABLE subscription (
  id            uuid CONSTRAINT subscription_pk PRIMARY KEY DEFAULT uuidv7(),
  member_id     uuid NOT NULL CONSTRAINT subscription_member_id_fk REFERENCES member (id),
  plan_id       uuid NOT NULL CONSTRAINT subscription_plan_id_fk REFERENCES plan (id),
  starts_on     date NOT NULL,
  ends_on       date,
  monthly_price numeric(8, 2) NOT NULL CONSTRAINT subscription_monthly_price_ck CHECK (monthly_price >= 0),
  CONSTRAINT subscription_dates_ck CHECK (ends_on >= starts_on)
);

CREATE TABLE class_type (
  id   uuid CONSTRAINT class_type_pk PRIMARY KEY DEFAULT uuidv7(),
  name text NOT NULL CONSTRAINT class_type_name_uk UNIQUE
);

CREATE TABLE instructor (
  id            uuid CONSTRAINT instructor_pk PRIMARY KEY DEFAULT uuidv7(),
  employee_code text NOT NULL CONSTRAINT instructor_employee_code_uk UNIQUE,
  full_name     text NOT NULL
);

CREATE TABLE class_session (
  id            uuid CONSTRAINT class_session_pk PRIMARY KEY DEFAULT uuidv7(),
  class_type_id uuid NOT NULL CONSTRAINT class_session_class_type_id_fk REFERENCES class_type (id),
  instructor_id uuid NOT NULL CONSTRAINT class_session_instructor_id_fk REFERENCES instructor (id),
  room          text NOT NULL,
  starts_at     timestamptz NOT NULL,
  capacity      integer NOT NULL CONSTRAINT class_session_capacity_ck CHECK (capacity > 0)
);

-- FACTUAL. Cancelling sets cancelled_at; the row stays.
-- Not checkable by a constraint: active bookings of a session <= its capacity (it counts other rows).
-- It is enforced in the booking transaction (lock the session row, count, insert).
CREATE TABLE booking (
  id               uuid CONSTRAINT booking_pk PRIMARY KEY DEFAULT uuidv7(),
  class_session_id uuid NOT NULL CONSTRAINT booking_class_session_id_fk REFERENCES class_session (id),
  member_id        uuid NOT NULL CONSTRAINT booking_member_id_fk REFERENCES member (id),
  booked_at        timestamptz NOT NULL,
  cancelled_at     timestamptz,
  CONSTRAINT booking_session_member_u UNIQUE (class_session_id, member_id),
  CONSTRAINT booking_cancelled_ck CHECK (cancelled_at >= booked_at)
);""",
     "rubric": [
         "Members with a unique membership number; email optional and unique.", "Plans hold today's monthly price.",
         "A subscription references member and plan and copies the agreed monthly price.",
         "Subscription end date is nullable and cannot precede the start.",
         "Class types, instructors and class sessions are separate tables.", "A session references its class type and instructor; capacity > 0.",
         "A booking references member and session; at most one booking per member and session.",
         "Cancellation is a timestamp on the booking (not a delete, not a flag).",
         "The capacity rule is named in a comment as not checkable by constraints, with where it is enforced.",
         "Primary keys everywhere, foreign keys for references, NOT NULL for compulsory columns, named constraints.",
     ],
     "explanation": "The agreed price is a copied value. Bookings are facts with an appendix (cancellation). Capacity is a rule over other rows: enforce it in the transaction that books (lock the session, count, insert)."},

    # ================================================================ 3. maintenance
    {"id": "maintenance", "title": "Work orders in a factory", "level": "exam",
     "statement": """
       A factory's maintenance department wants to replace its spreadsheet.

       - The plant is divided into **areas** (code, name). Each **machine** has a code on a plate, a name, an area, the date
         it was commissioned and, eventually, the date it was decommissioned. Decommissioned machines stay in the system.
       - **Technicians** have an employee code, a name and a trade. Some are assigned to an area, some float between areas.
       - A **work order** is opened for one machine: a code (WO-00001...), when it was opened, a description and a priority from
         1 (urgent) to 5. It is closed when the work is finished; it cannot be closed before it was opened.
       - A work order is carried out in numbered **steps** (1, 2, 3... within each order). Each step records which technician
         did it, when, and how many hours it took (more than zero).
       - **Parts** have a code, a name and a current unit price. When parts are used on a work order, record which part,
         how many, and the price **at the time of use** (prices change). A part appears at most once per work order.
       - Management asks for the cost of each order and the hours per technician.
       """,
     "deliverable": DELIVERABLE,
     "concepts": {
         "area": {"synonyms": ["zone", "section", "plant_area"], "attrs": {"code": {"synonyms": ["area_code"]}}},
         "machine": {"synonyms": ["equipment", "asset"], "attrs": {"code": {"synonyms": ["machine_code", "plate"]},
                     "decommissioned_on": {"synonyms": ["decommissioned", "retired_on", "removed_on", "decommission_date", "decommissioned_at"]},
                     "commissioned_on": {"synonyms": ["commissioned", "installed_on", "commission_date", "commissioned_at"]}}},
         "technician": {"synonyms": ["employee", "worker", "mechanic", "tech"], "attrs": {"employee_code": {"synonyms": ["code", "employee_no"]}}},
         "work_order": {"synonyms": ["order", "job", "ticket", "maintenance_order", "workorder"],
                        "attrs": {"code": {"synonyms": ["order_code", "wo_code", "number"]}, "priority": {"synonyms": ["prio"]},
                                  "opened_at": {"synonyms": ["opened_on", "created_at", "open_at", "opened"]},
                                  "closed_at": {"synonyms": ["closed_on", "close_at", "closed", "finished_at"]}}},
         "work_step": {"synonyms": ["step", "task", "intervention", "work_order_step", "activity", "labour"],
                       "attrs": {"step_no": {"synonyms": ["step_number", "number", "seq", "position", "line_no"]},
                                 "hours": {"synonyms": ["duration_hours", "duration", "hours_spent", "time_spent"]}}},
         "part": {"synonyms": ["spare_part", "component", "item"], "attrs": {"code": {"synonyms": ["part_code"]}, "unit_price": {"synonyms": ["price"]}}},
         "part_use": {"synonyms": ["used_part", "work_order_part", "part_usage", "consumption", "order_part", "parts_used"],
                      "attrs": {"quantity": {"synonyms": ["qty", "amount", "units"]},
                                "unit_price_at_use": {"synonyms": ["unit_price", "price", "price_at_use", "cost"]}}},
     },
     "checks": [
         T("area"), T("machine"), T("technician"), T("work_order"), T("work_step"), T("part"), T("part_use"),
         UQ("machine", {"code": "M-77"}, "Machine codes are unique"), FK("machine", "area"),
         NUL("machine.decommissioned_on", "A machine in service has no decommission date"),
         FK("technician", "area", required=False, label="A technician's area is optional"),
         UQ("work_order", {"code": "WO-99999"}, "Work-order codes are unique"), FK("work_order", "machine"),
         REJ("work_order", {"priority": 0}, "Priority 0 is refused"), REJ("work_order", {"priority": 6}, "Priority 6 is refused"),
         ORD("work_order", "opened_at", "closed_at", "An order cannot close before it opens"),
         FK("work_step", "work_order"), PKP("work_step", "work_order", "A step's key includes its work order"),
         UQS("work_step", "work_order", {"step_no": 1}, "Step numbers are unique within an order and repeat across orders"),
         FK("work_step", "technician"), REJ("work_step", {"hours": 0}, "A step of 0 hours is refused"),
         FK("part_use", "part"), FK("part_use", "work_order"),
         NN("part_use.unit_price_at_use", "The price at the time of use is stored"),
         REJ("part_use", {"quantity": 0}, "Quantity 0 is refused"),
         UQ("part_use", {}, "A part appears at most once per work order", trust="partial"),
     ],
     "reference": """CREATE TABLE area (
  id   uuid CONSTRAINT area_pk PRIMARY KEY DEFAULT uuidv7(),
  code text NOT NULL CONSTRAINT area_code_uk UNIQUE,
  name text NOT NULL CONSTRAINT area_name_u UNIQUE
);

-- ACTUAL. Decommissioned machines stay: decommissioned_on records the day.
CREATE TABLE machine (
  id                uuid CONSTRAINT machine_pk PRIMARY KEY DEFAULT uuidv7(),
  code              text NOT NULL CONSTRAINT machine_code_uk UNIQUE,
  name              text NOT NULL,
  area_id           uuid NOT NULL CONSTRAINT machine_area_id_fk REFERENCES area (id),
  commissioned_on   date NOT NULL,
  decommissioned_on date,
  CONSTRAINT machine_dates_ck CHECK (decommissioned_on >= commissioned_on)
);

CREATE TABLE technician (
  id            uuid CONSTRAINT technician_pk PRIMARY KEY DEFAULT uuidv7(),
  employee_code text NOT NULL CONSTRAINT technician_employee_code_uk UNIQUE,
  name          text NOT NULL,
  trade         text NOT NULL,
  area_id       uuid CONSTRAINT technician_area_id_fk REFERENCES area (id)   -- NULL: floats between areas
);

CREATE TABLE part (
  id         uuid CONSTRAINT part_pk PRIMARY KEY DEFAULT uuidv7(),
  code       text NOT NULL CONSTRAINT part_code_uk UNIQUE,
  name       text NOT NULL,
  unit_price numeric(8, 2) NOT NULL CONSTRAINT part_unit_price_ck CHECK (unit_price >= 0)
);

-- FACTUAL with an appendix (closed_at).
CREATE TABLE work_order (
  id          uuid CONSTRAINT work_order_pk PRIMARY KEY DEFAULT uuidv7(),
  code        text NOT NULL CONSTRAINT work_order_code_uk UNIQUE,
  machine_id  uuid NOT NULL CONSTRAINT work_order_machine_id_fk REFERENCES machine (id),
  description text NOT NULL,
  priority    smallint NOT NULL CONSTRAINT work_order_priority_ck CHECK (priority BETWEEN 1 AND 5),
  opened_at   timestamptz NOT NULL,
  closed_at   timestamptz,
  CONSTRAINT work_order_closed_ck CHECK (closed_at >= opened_at)
);

-- FACTUAL, EXISTENTIAL to the work order: numbered within it.
CREATE TABLE work_step (
  work_order_id uuid NOT NULL CONSTRAINT work_step_work_order_id_fk REFERENCES work_order (id),
  id            uuid NOT NULL DEFAULT uuidv7(),
  step_no       integer NOT NULL CONSTRAINT work_step_step_no_ck CHECK (step_no > 0),
  technician_id uuid NOT NULL CONSTRAINT work_step_technician_id_fk REFERENCES technician (id),
  done_at       timestamptz NOT NULL,
  hours         numeric(4, 1) NOT NULL CONSTRAINT work_step_hours_ck CHECK (hours > 0),
  CONSTRAINT work_step_pk PRIMARY KEY (work_order_id, id),
  CONSTRAINT work_step_id_uk UNIQUE (id),
  CONSTRAINT work_step_order_step_u UNIQUE (work_order_id, step_no)
);

-- FACTUAL, EXISTENTIAL to the work order. The unit price is COPIED at the time of use.
CREATE TABLE part_use (
  work_order_id     uuid NOT NULL CONSTRAINT part_use_work_order_id_fk REFERENCES work_order (id),
  id                uuid NOT NULL DEFAULT uuidv7(),
  part_id           uuid NOT NULL CONSTRAINT part_use_part_id_fk REFERENCES part (id),
  quantity          integer NOT NULL CONSTRAINT part_use_quantity_ck CHECK (quantity > 0),
  unit_price_at_use numeric(8, 2) NOT NULL CONSTRAINT part_use_unit_price_at_use_ck CHECK (unit_price_at_use >= 0),
  CONSTRAINT part_use_pk PRIMARY KEY (work_order_id, id),
  CONSTRAINT part_use_id_uk UNIQUE (id),
  CONSTRAINT part_use_order_part_u UNIQUE (work_order_id, part_id)
);""",
     "rubric": [
         "Areas and machines as tables; machine code unique; area mandatory.", "Decommissioned machines stay (a date, not a delete or flag).",
         "Technician area optional (nullable foreign key).", "Work order: unique code, machine, opened time, description, priority 1–5.",
         "Closed time nullable and not before opened.", "Steps are existential to the order: key includes the order, number unique within it.",
         "Each step names its technician and hours > 0.", "Part use copies the unit price at the time of use.",
         "A part appears at most once per order; quantity > 0.", "Order cost and hours per technician are derivable (not stored).",
         "Primary keys, foreign keys, NOT NULL and named constraints throughout.",
     ],
     "explanation": "Work orders are facts with an appendix (closing). Steps and part uses are existential children of the order. The part price is copied. Costs and hours are derived by queries."},

    # ================================================================ 4. university
    {"id": "university", "title": "Subjects, editions and grades", "level": "intermediate",
     "statement": """
       A university school wants to record its teaching.

       - The school offers **degrees** (code, name). Each **subject** has a code, a name, a number of ECTS credits (more than 0)
         and belongs to one degree.
       - A subject is taught once per academic year: an **edition** (for example *DBD 2026*). Each edition has a coordinating
         **teacher** (employee code, name, unique email). There is at most one edition of a subject per year.
       - **Students** have a student number, a name and a unique email.
       - Students **enrol** in editions. A student enrols in an edition at most once. The enrolment records the date and,
         once known, the final grade from 0 to 10.
       - The school needs, for example, the students of an edition, the average grade per edition and the history of a student.
       """,
     "deliverable": DELIVERABLE,
     "concepts": {
         "degree": {"synonyms": ["programme", "program", "study_plan", "master"], "attrs": {"code": {"synonyms": ["degree_code"]}}},
         "subject": {"synonyms": ["course", "module", "asignatura"], "attrs": {"code": {"synonyms": ["subject_code"]},
                     "credits": {"synonyms": ["ects", "ects_credits"]}}},
         "edition": {"synonyms": ["subject_edition", "course_edition", "offering", "course_offering", "subject_year", "class"],
                     "attrs": {"academic_year": {"synonyms": ["year", "start_year", "course_year"]}}},
         "teacher": {"synonyms": ["professor", "lecturer", "instructor", "coordinator"], "attrs": {"email": {"synonyms": EMAIL}}},
         "student": {"synonyms": ["pupil", "learner"], "attrs": {"student_no": {"synonyms": ["student_number", "number", "code", "student_code"]},
                     "email": {"synonyms": EMAIL}}},
         "enrollment": {"synonyms": ["enrolment", "registration", "matriculation", "enroll"],
                        "attrs": {"final_grade": {"synonyms": ["grade", "mark", "final_mark", "score"]}}},
     },
     "checks": [
         T("degree"), T("subject"), T("edition"), T("teacher"), T("student"), T("enrollment"),
         UQ("subject", {"code": "DBD-01"}, "Subject codes are unique"), FK("subject", "degree"),
         REJ("subject", {"credits": 0}, "A subject with 0 credits is refused"),
         FK("edition", "subject"), PKP("edition", "subject", "An edition's key includes its subject"),
         UQS("edition", "subject", {"academic_year": 2026}, "One edition per subject and year; other subjects can use the same year"),
         FK("edition", "teacher", label="An edition has a coordinating teacher"),
         UQ("teacher", {"email": "t@uni.es"}, "Teacher emails are unique"),
         UQ("student", {"student_no": "S-2026-001"}, "Student numbers are unique"),
         FK("enrollment", "student"), FK("enrollment", "edition"),
         UQ("enrollment", {}, "A student enrols in an edition at most once", trust="partial"),
         NUL("enrollment.final_grade", "The grade is empty until known"),
         REJ("enrollment", {"final_grade": 11}, "A grade of 11 is refused"), REJ("enrollment", {"final_grade": -1}, "A negative grade is refused"),
         ACC("enrollment", {"final_grade": 0}, "A grade of 0 is accepted"),
     ],
     "reference": """CREATE TABLE degree (
  id   uuid CONSTRAINT degree_pk PRIMARY KEY DEFAULT uuidv7(),
  code text NOT NULL CONSTRAINT degree_code_uk UNIQUE,
  name text NOT NULL
);

CREATE TABLE subject (
  id        uuid CONSTRAINT subject_pk PRIMARY KEY DEFAULT uuidv7(),
  code      text NOT NULL CONSTRAINT subject_code_uk UNIQUE,
  name      text NOT NULL,
  credits   numeric(4, 1) NOT NULL CONSTRAINT subject_credits_ck CHECK (credits > 0),
  degree_id uuid NOT NULL CONSTRAINT subject_degree_id_fk REFERENCES degree (id)
);

CREATE TABLE teacher (
  id            uuid CONSTRAINT teacher_pk PRIMARY KEY DEFAULT uuidv7(),
  employee_code text NOT NULL CONSTRAINT teacher_employee_code_uk UNIQUE,
  full_name     text NOT NULL,
  email         text NOT NULL CONSTRAINT teacher_email_u UNIQUE
);

-- EXISTENTIAL to the subject: "the 2026 edition" means nothing without the subject.
CREATE TABLE edition (
  subject_id    uuid NOT NULL CONSTRAINT edition_subject_id_fk REFERENCES subject (id),
  id            uuid NOT NULL DEFAULT uuidv7(),
  academic_year integer NOT NULL CONSTRAINT edition_academic_year_ck CHECK (academic_year BETWEEN 2000 AND 2100),
  teacher_id    uuid NOT NULL CONSTRAINT edition_teacher_id_fk REFERENCES teacher (id),
  CONSTRAINT edition_pk PRIMARY KEY (subject_id, id),
  CONSTRAINT edition_id_uk UNIQUE (id),
  CONSTRAINT edition_subject_year_u UNIQUE (subject_id, academic_year)
);

CREATE TABLE student (
  id         uuid CONSTRAINT student_pk PRIMARY KEY DEFAULT uuidv7(),
  student_no text NOT NULL CONSTRAINT student_student_no_uk UNIQUE,
  full_name  text NOT NULL,
  email      text NOT NULL CONSTRAINT student_email_u UNIQUE
);

-- FACTUAL with an appendix (the grade, empty until known).
CREATE TABLE enrollment (
  id          uuid CONSTRAINT enrollment_pk PRIMARY KEY DEFAULT uuidv7(),
  student_id  uuid NOT NULL CONSTRAINT enrollment_student_id_fk REFERENCES student (id),
  subject_id  uuid NOT NULL,
  edition_id  uuid NOT NULL,
  enrolled_on date NOT NULL,
  final_grade numeric(4, 2) CONSTRAINT enrollment_final_grade_ck CHECK (final_grade BETWEEN 0 AND 10),
  CONSTRAINT enrollment_edition_fk FOREIGN KEY (subject_id, edition_id) REFERENCES edition (subject_id, id),
  CONSTRAINT enrollment_student_edition_u UNIQUE (student_id, edition_id)
);""",
     "rubric": [
         "Degrees and subjects; subject code unique; credits > 0; subject belongs to a degree.",
         "Editions are existential to the subject (key includes the subject).", "At most one edition per subject and year.",
         "Each edition has a coordinating teacher (mandatory foreign key).", "Students and teachers with unique identifiers and emails.",
         "Enrolment references the student and the edition (not just the subject).", "A student enrols in an edition at most once.",
         "Final grade nullable, between 0 and 10.", "Averages and histories are derived by queries, not stored.",
         "Primary keys, foreign keys, NOT NULL, named constraints.",
     ],
     "explanation": "The edition is the key idea: a subject is the catalogue entry, an edition is one year's run of it, existential to the subject. Enrolments point at the edition."},

    # ================================================================ 5. outpatient clinic
    {"id": "outpatients", "title": "An outpatient clinic", "level": "intermediate",
     "statement": """
       An outpatient clinic needs a database for appointments and prescriptions.

       - **Patients** have a record number, a name, a birth date and, optionally, a national ID (unique when present).
       - **Doctors** have a licence number, a name and a specialty.
       - An **appointment** is a patient seeing a doctor at a scheduled time. A doctor cannot have two appointments at the same
         time. The clinic records when the patient arrived (empty until then) and, if the appointment is cancelled, when.
       - During an appointment the doctor may write **prescriptions**: each one is for one **drug** from the clinic's list
         (code, name), with a dose in mg (more than 0), times per day (1 to 24) and a number of days (more than 0).
         A drug is prescribed at most once per appointment.
       """,
     "deliverable": DELIVERABLE,
     "concepts": {
         "patient": {"synonyms": ["client"], "attrs": {"record_no": {"synonyms": ["record_number", "medical_record", "history_no", "code"]},
                     "national_id": {"synonyms": ["dni", "nif", "id_number", "national_id_number"]}}},
         "doctor": {"synonyms": ["physician", "practitioner"], "attrs": {"licence_no": {"synonyms": ["license_no", "licence_number", "license_number", "licence", "license"]}}},
         "appointment": {"synonyms": ["visit", "consultation", "booking"],
                         "attrs": {"scheduled_at": {"synonyms": ["starts_at", "date_time", "at", "appointment_at", "scheduled"]},
                                   "arrived_at": {"synonyms": ["arrival", "arrived", "checked_in_at"]},
                                   "cancelled_at": {"synonyms": ["cancelled", "canceled_at", "cancelled_on"]}}},
         "drug": {"synonyms": ["medicine", "medication", "drug_catalogue", "product"], "attrs": {"code": {"synonyms": ["drug_code"]}}},
         "prescription": {"synonyms": ["prescribed_drug", "prescription_line", "treatment"],
                          "attrs": {"dose_mg": {"synonyms": ["dose", "dosage", "mg"]}, "per_day": {"synonyms": ["times_per_day", "frequency", "daily_times"]},
                                    "days": {"synonyms": ["duration_days", "duration", "num_days"]}}},
     },
     "checks": [
         T("patient"), T("doctor"), T("appointment"), T("drug"), T("prescription"),
         UQ("patient", {"record_no": "H-1"}, "Record numbers are unique"), NUL("patient.national_id", "National ID is optional"),
         UQ("patient", {"national_id": "12345678Z"}, "Two patients cannot share a national ID"),
         UQ("doctor", {"licence_no": "28/1"}, "Licence numbers are unique"),
         FK("appointment", "patient"), FK("appointment", "doctor"),
         UQ("appointment", {"scheduled_at": "2026-03-10 10:00+00"}, "A doctor cannot have two appointments at the same time", trust="partial"),
         NUL("appointment.arrived_at", "Arrival time is empty until the patient arrives"), NUL("appointment.cancelled_at", "Cancellation time is optional"),
         FK("prescription", "appointment"), FK("prescription", "drug"),
         REJ("prescription", {"dose_mg": 0}, "A dose of 0 mg is refused"), REJ("prescription", {"per_day": 25}, "25 times a day is refused"),
         REJ("prescription", {"days": 0}, "0 days is refused"),
         UQ("prescription", {}, "A drug is prescribed at most once per appointment", trust="partial"),
     ],
     "reference": """CREATE TABLE patient (
  id          uuid CONSTRAINT patient_pk PRIMARY KEY DEFAULT uuidv7(),
  record_no   text NOT NULL CONSTRAINT patient_record_no_uk UNIQUE,
  full_name   text NOT NULL,
  birth_date  date NOT NULL,
  national_id text CONSTRAINT patient_national_id_u UNIQUE
);

CREATE TABLE doctor (
  id         uuid CONSTRAINT doctor_pk PRIMARY KEY DEFAULT uuidv7(),
  licence_no text NOT NULL CONSTRAINT doctor_licence_no_uk UNIQUE,
  full_name  text NOT NULL,
  specialty  text NOT NULL
);

-- FACTUAL with appendices (arrival, cancellation).
CREATE TABLE appointment (
  id           uuid CONSTRAINT appointment_pk PRIMARY KEY DEFAULT uuidv7(),
  patient_id   uuid NOT NULL CONSTRAINT appointment_patient_id_fk REFERENCES patient (id),
  doctor_id    uuid NOT NULL CONSTRAINT appointment_doctor_id_fk REFERENCES doctor (id),
  scheduled_at timestamptz NOT NULL,
  arrived_at   timestamptz,
  cancelled_at timestamptz,
  CONSTRAINT appointment_doctor_time_u UNIQUE (doctor_id, scheduled_at)
);

CREATE TABLE drug (
  id   uuid CONSTRAINT drug_pk PRIMARY KEY DEFAULT uuidv7(),
  code text NOT NULL CONSTRAINT drug_code_uk UNIQUE,
  name text NOT NULL
);

-- EXISTENTIAL to the appointment.
CREATE TABLE prescription (
  appointment_id uuid NOT NULL CONSTRAINT prescription_appointment_id_fk REFERENCES appointment (id),
  id             uuid NOT NULL DEFAULT uuidv7(),
  drug_id        uuid NOT NULL CONSTRAINT prescription_drug_id_fk REFERENCES drug (id),
  dose_mg        numeric(8, 2) NOT NULL CONSTRAINT prescription_dose_mg_ck CHECK (dose_mg > 0),
  per_day        integer NOT NULL CONSTRAINT prescription_per_day_ck CHECK (per_day BETWEEN 1 AND 24),
  days           integer NOT NULL CONSTRAINT prescription_days_ck CHECK (days > 0),
  CONSTRAINT prescription_pk PRIMARY KEY (appointment_id, id),
  CONSTRAINT prescription_id_uk UNIQUE (id),
  CONSTRAINT prescription_appointment_drug_u UNIQUE (appointment_id, drug_id)
);""",
     "rubric": [
         "Patients: unique record number; optional, unique national ID.", "Doctors: unique licence number.",
         "Appointments reference patient and doctor; one doctor cannot be booked twice at the same time.",
         "Arrival and cancellation are nullable timestamps (no status column to disagree).",
         "Prescriptions are existential to the appointment and reference a drug.", "Dose, frequency and days have CHECK constraints.",
         "A drug at most once per appointment.", "Primary keys, foreign keys, NOT NULL, named constraints.",
     ],
     "explanation": "Appointments are facts; arrival and cancellation are appendices recorded as timestamps. Prescriptions belong to the appointment."},

    # ================================================================ 6. parcels
    {"id": "parcels", "title": "Parcel tracking", "level": "exam",
     "statement": """
       A courier company wants to track shipments.

       - **Customers** (code, name) send **shipments**. A shipment has a tracking code printed on the label, the sender
         (a customer), the recipient's name and address, and when it was created.
       - A shipment contains one or more **packages**, numbered 1, 2, 3... within the shipment, each with a weight in kg
         (more than 0).
       - The company has **depots** (code, city) and **drivers** (employee code, name).
       - Every time something happens to a shipment, a **tracking event** is recorded: when, what kind (`received`,
         `in_transit`, `out_for_delivery`, `delivered`, `failed_delivery`), at which depot (if any) and by which driver (if any).
         Events are never changed or deleted.
       - Customers ask: *where is my shipment now?* The answer is the latest event. It must never disagree with the events.
       """,
     "deliverable": DELIVERABLE,
     "concepts": {
         "customer": {"synonyms": ["sender", "client"], "attrs": {"code": {"synonyms": ["customer_code"]}}},
         "shipment": {"synonyms": ["consignment", "delivery", "order"], "attrs": {"tracking_code": {"synonyms": ["tracking_number", "tracking", "code", "label_code"]},
                      "recipient_name": {"synonyms": ["recipient", "to_name", "addressee"]}}},
         "package": {"synonyms": ["parcel", "box", "piece", "item"], "attrs": {"package_no": {"synonyms": ["number", "package_number", "seq", "position"]},
                     "weight_kg": {"synonyms": ["weight", "kg"]}}},
         "depot": {"synonyms": ["hub", "warehouse", "branch"], "attrs": {}},
         "driver": {"synonyms": ["courier", "employee"], "attrs": {}},
         "tracking_event": {"synonyms": ["event", "status_event", "shipment_event", "tracking", "scan"],
                            "attrs": {"kind": {"synonyms": ["type", "event_type", "status", "event_kind"]},
                                      "occurred_at": {"synonyms": ["at", "happened_at", "event_at", "created_at", "time", "recorded_at"]}}},
     },
     "checks": [
         T("customer"), T("shipment"), T("package"), T("depot"), T("driver"), T("tracking_event"),
         UQ("shipment", {"tracking_code": "TRK-1"}, "Tracking codes are unique"), FK("shipment", "customer"),
         FK("package", "shipment"), PKP("package", "shipment"),
         UQS("package", "shipment", {"package_no": 1}, "Package numbers are unique within a shipment"),
         REJ("package", {"weight_kg": 0}, "A package of 0 kg is refused"),
         FK("tracking_event", "shipment"), FK("tracking_event", "depot", required=False, label="An event's depot is optional"),
         FK("tracking_event", "driver", required=False, label="An event's driver is optional"),
         REJ("tracking_event", {"kind": "lost_in_space"}, "An unknown event kind is refused"),
         ACC("tracking_event", {"kind": "delivered"}, "A 'delivered' event is accepted"),
         NOCOL("shipment", r"^(status|current_status|state|location|current_depot_id|delivered)$", "No current-status column on the shipment",
               "The current state is the latest event; a stored copy would drift."),
     ],
     "reference": """CREATE TABLE customer (
  id   uuid CONSTRAINT customer_pk PRIMARY KEY DEFAULT uuidv7(),
  code text NOT NULL CONSTRAINT customer_code_uk UNIQUE,
  name text NOT NULL
);

CREATE TABLE shipment (
  id                uuid CONSTRAINT shipment_pk PRIMARY KEY DEFAULT uuidv7(),
  tracking_code     text NOT NULL CONSTRAINT shipment_tracking_code_uk UNIQUE,
  customer_id       uuid NOT NULL CONSTRAINT shipment_customer_id_fk REFERENCES customer (id),
  recipient_name    text NOT NULL,
  recipient_address text NOT NULL,
  created_at        timestamptz NOT NULL
  -- no status column: "where is it now?" is the latest tracking_event.
);

-- EXISTENTIAL to the shipment.
CREATE TABLE package (
  shipment_id uuid NOT NULL CONSTRAINT package_shipment_id_fk REFERENCES shipment (id),
  id          uuid NOT NULL DEFAULT uuidv7(),
  package_no  integer NOT NULL CONSTRAINT package_package_no_ck CHECK (package_no > 0),
  weight_kg   numeric(7, 2) NOT NULL CONSTRAINT package_weight_kg_ck CHECK (weight_kg > 0),
  CONSTRAINT package_pk PRIMARY KEY (shipment_id, id),
  CONSTRAINT package_id_uk UNIQUE (id),
  CONSTRAINT package_shipment_no_u UNIQUE (shipment_id, package_no)
);

CREATE TABLE depot (
  id   uuid CONSTRAINT depot_pk PRIMARY KEY DEFAULT uuidv7(),
  code text NOT NULL CONSTRAINT depot_code_uk UNIQUE,
  city text NOT NULL
);

CREATE TABLE driver (
  id            uuid CONSTRAINT driver_pk PRIMARY KEY DEFAULT uuidv7(),
  employee_code text NOT NULL CONSTRAINT driver_employee_code_uk UNIQUE,
  full_name     text NOT NULL
);

-- FACTUAL and immutable: an insert-only history.
CREATE TABLE tracking_event (
  id          uuid CONSTRAINT tracking_event_pk PRIMARY KEY DEFAULT uuidv7(),
  shipment_id uuid NOT NULL CONSTRAINT tracking_event_shipment_id_fk REFERENCES shipment (id),
  occurred_at timestamptz NOT NULL,
  kind        text NOT NULL CONSTRAINT tracking_event_kind_ck
              CHECK (kind IN ('received', 'in_transit', 'out_for_delivery', 'delivered', 'failed_delivery')),
  depot_id    uuid CONSTRAINT tracking_event_depot_id_fk REFERENCES depot (id),
  driver_id   uuid CONSTRAINT tracking_event_driver_id_fk REFERENCES driver (id)
);""",
     "rubric": [
         "Shipment with a unique tracking code, referencing the sending customer.", "Packages are existential to the shipment, numbered within it, weight > 0.",
         "Tracking events are a separate, insert-only table referencing the shipment.", "Event kind restricted to the listed values.",
         "Depot and driver are optional references on the event.", "No stored current status: it is the latest event.",
         "Primary keys, foreign keys, NOT NULL, named constraints.",
     ],
     "explanation": "The status of a shipment is a history of facts. Storing the 'current status' as well would let the two disagree; the latest event answers the question."},

    # ================================================================ 7. EV charging
    {"id": "charging", "title": "An EV charging network", "level": "intermediate",
     "statement": """
       An EV charging operator wants a database.

       - **Stations** have a code, a name and an address. Each station has **chargers** numbered 1, 2, 3... within the station,
         each with a connector type (`CCS2`, `Type2` or `CHAdeMO`) and a power in kW (more than 0).
       - The price per kWh is set per station and changes over time. The operator wants the full **price history**: each price
         applies from a date until the next one. A station has at most one price starting on a given date.
       - **Customers** have a code and an optional email (unique when present).
       - A **charging session** is one customer on one charger: start time, end time and energy delivered (both empty while
         charging), and the price per kWh **charged** for that session.
       """,
     "deliverable": DELIVERABLE,
     "concepts": {
         "station": {"synonyms": ["site", "charging_station", "location"], "attrs": {"code": {"synonyms": ["station_code"]}}},
         "charger": {"synonyms": ["charge_point", "point", "connector", "plug", "outlet"],
                     "attrs": {"number": {"synonyms": ["charger_no", "charger_number", "num", "position"]},
                               "connector": {"synonyms": ["connector_type", "plug_type", "type"]}, "power_kw": {"synonyms": ["power", "kw", "max_kw"]}}},
         "station_price": {"synonyms": ["price", "tariff", "price_history", "station_tariff", "rate"],
                           "attrs": {"valid_from": {"synonyms": ["from_date", "starts_on", "effective_from", "start_date", "applies_from"]},
                                     "price_per_kwh": {"synonyms": ["price", "kwh_price", "rate"]}}},
         "customer": {"synonyms": ["driver", "user", "client"], "attrs": {"email": {"synonyms": EMAIL}}},
         "charging_session": {"synonyms": ["session", "charge", "charging"],
                              "attrs": {"started_at": {"synonyms": ["start", "starts_at", "start_time"]},
                                        "ended_at": {"synonyms": ["end", "ends_at", "end_time", "finished_at"]},
                                        "energy_kwh": {"synonyms": ["energy", "kwh"]},
                                        "price_per_kwh": {"synonyms": ["price", "unit_price", "kwh_price", "rate"]}}},
     },
     "checks": [
         T("station"), T("charger"), T("station_price"), T("customer"), T("charging_session"),
         UQ("station", {"code": "ST-1"}, "Station codes are unique"),
         FK("charger", "station"), PKP("charger", "station"),
         UQS("charger", "station", {"number": 1}, "Charger numbers are unique within a station"),
         REJ("charger", {"connector": "USB"}, "An unknown connector type is refused"), REJ("charger", {"power_kw": 0}, "0 kW is refused"),
         FK("station_price", "station"),
         UQ("station_price", {"valid_from": "2026-01-01"}, "One price per station and start date", trust="partial"),
         UQ("customer", {"email": "a@b.es"}, "Customer emails are unique"), NUL("customer.email", "Email is optional"),
         FK("charging_session", "charger"), FK("charging_session", "customer"),
         NN("charging_session.price_per_kwh", "The session stores the price it was charged at"),
         NUL("charging_session.ended_at", "A session in progress has no end"), NUL("charging_session.energy_kwh", "A session in progress has no energy yet"),
         ORD("charging_session", "started_at", "ended_at", "A session cannot end before it starts"),
     ],
     "reference": """CREATE TABLE station (
  id      uuid CONSTRAINT station_pk PRIMARY KEY DEFAULT uuidv7(),
  code    text NOT NULL CONSTRAINT station_code_uk UNIQUE,
  name    text NOT NULL,
  address text NOT NULL
);

-- EXISTENTIAL to the station.
CREATE TABLE charger (
  station_id uuid NOT NULL CONSTRAINT charger_station_id_fk REFERENCES station (id),
  id         uuid NOT NULL DEFAULT uuidv7(),
  number     integer NOT NULL CONSTRAINT charger_number_ck CHECK (number > 0),
  connector  text NOT NULL CONSTRAINT charger_connector_ck CHECK (connector IN ('CCS2', 'Type2', 'CHAdeMO')),
  power_kw   numeric(5, 1) NOT NULL CONSTRAINT charger_power_kw_ck CHECK (power_kw > 0),
  CONSTRAINT charger_pk PRIMARY KEY (station_id, id),
  CONSTRAINT charger_id_uk UNIQUE (id),
  CONSTRAINT charger_station_number_u UNIQUE (station_id, number)
);

-- HISTORICAL: each price applies from valid_from until the next row of the same station.
CREATE TABLE station_price (
  station_id    uuid NOT NULL CONSTRAINT station_price_station_id_fk REFERENCES station (id),
  valid_from    date NOT NULL,
  price_per_kwh numeric(6, 3) NOT NULL CONSTRAINT station_price_price_ck CHECK (price_per_kwh > 0),
  CONSTRAINT station_price_pk PRIMARY KEY (station_id, valid_from)
);

CREATE TABLE customer (
  id    uuid CONSTRAINT customer_pk PRIMARY KEY DEFAULT uuidv7(),
  code  text NOT NULL CONSTRAINT customer_code_uk UNIQUE,
  name  text NOT NULL,
  email text CONSTRAINT customer_email_u UNIQUE
);

-- FACTUAL. The price is COPIED: the session keeps what it was charged at.
CREATE TABLE charging_session (
  id            uuid CONSTRAINT charging_session_pk PRIMARY KEY DEFAULT uuidv7(),
  customer_id   uuid NOT NULL CONSTRAINT charging_session_customer_id_fk REFERENCES customer (id),
  station_id    uuid NOT NULL,
  charger_id    uuid NOT NULL,
  started_at    timestamptz NOT NULL,
  ended_at      timestamptz,
  energy_kwh    numeric(7, 2) CONSTRAINT charging_session_energy_ck CHECK (energy_kwh >= 0),
  price_per_kwh numeric(6, 3) NOT NULL,
  CONSTRAINT charging_session_charger_fk FOREIGN KEY (station_id, charger_id) REFERENCES charger (station_id, id),
  CONSTRAINT charging_session_end_ck CHECK (ended_at > started_at),
  CONSTRAINT charging_session_finished_ck CHECK ((ended_at IS NULL) = (energy_kwh IS NULL))
);""",
     "rubric": [
         "Chargers are existential to the station, numbered within it.", "Connector types and power are constrained.",
         "Price history: one row per station and start date (a historical table), not a single overwritten column.",
         "Sessions reference the charger (via its full key) and the customer.", "Sessions copy the price per kWh charged.",
         "End time and energy are nullable while charging and consistent with each other.", "End after start.",
         "Primary keys, foreign keys, NOT NULL, named constraints.",
     ],
     "explanation": "Three patterns in one case: an existential child (charger), a historical table (price history keyed by start date) and a fact that copies the price."},

    # ================================================================ 8. public transport
    {"id": "transit", "title": "Bus lines and trips", "level": "exam",
     "statement": """
       A city bus company wants a database for its network.

       - **Lines** have a code (for example `L1`) and a name. **Stops** have a code and a name.
       - A line visits its stops in order. For each line, store the sequence of stops: position 1, 2, 3... Two stops of a line
         never share a position. The same stop can be on many lines.
       - **Buses** have a plate and a number of places (more than 0). **Drivers** have an employee code and a name.
       - A **trip** is one run of a line by one bus and one driver, departing at a given time. A bus cannot start two trips at
         the same time.
       - Passengers **validate** their card when boarding: the card number, the trip and the stop where they boarded, and the time.
       - Rule: the boarding stop must be one of the trip's line stops. Say whether your tables can check it.
       """,
     "deliverable": DELIVERABLE,
     "concepts": {
         "line": {"synonyms": ["route", "bus_line"], "attrs": {"code": {"synonyms": ["line_code"]}}},
         "stop": {"synonyms": ["bus_stop", "station"], "attrs": {"code": {"synonyms": ["stop_code"]}}},
         "line_stop": {"synonyms": ["route_stop", "itinerary", "line_stops", "stop_sequence", "line_itinerary"],
                       "attrs": {"position": {"synonyms": ["seq", "sequence", "order_no", "stop_order", "number", "pos"]}}},
         "bus": {"synonyms": ["vehicle", "coach"], "attrs": {"plate": {"synonyms": ["licence_plate", "license_plate", "registration"]},
                 "places": {"synonyms": ["capacity", "seats"]}}},
         "driver": {"synonyms": ["employee"], "attrs": {}},
         "trip": {"synonyms": ["run", "service", "journey"], "attrs": {"departs_at": {"synonyms": ["departure", "starts_at", "departure_at", "start_time"]}}},
         "validation": {"synonyms": ["boarding", "ticket", "tap", "card_validation"],
                        "attrs": {"card_number": {"synonyms": ["card", "card_no"]}}},
     },
     "checks": [
         T("line"), T("stop"), T("line_stop"), T("bus"), T("driver"), T("trip"), T("validation"),
         UQ("line", {"code": "L1"}, "Line codes are unique"), UQ("stop", {"code": "S-1"}, "Stop codes are unique"),
         FK("line_stop", "line"), FK("line_stop", "stop"),
         UQS("line_stop", "line", {"position": 1}, "Positions are unique within a line and repeat across lines"),
         REJ("line_stop", {"position": 0}, "Position 0 is refused"),
         UQ("bus", {"plate": "1234-ABC"}, "Plates are unique"), REJ("bus", {"places": 0}, "A bus with 0 places is refused"),
         FK("trip", "line"), FK("trip", "bus"), FK("trip", "driver"),
         UQ("trip", {"departs_at": "2026-03-10 08:00+00"}, "A bus cannot start two trips at the same time", trust="partial"),
         FK("validation", "trip"), FK("validation", "stop"),
         MAN("A comment explains that 'the boarding stop belongs to the trip's line' is not checked by a plain foreign key to stop (or the design enforces it with a composite foreign key to line_stop)"),
     ],
     "reference": """CREATE TABLE line (
  id   uuid CONSTRAINT line_pk PRIMARY KEY DEFAULT uuidv7(),
  code text NOT NULL CONSTRAINT line_code_uk UNIQUE,
  name text NOT NULL
);

CREATE TABLE stop (
  id   uuid CONSTRAINT stop_pk PRIMARY KEY DEFAULT uuidv7(),
  code text NOT NULL CONSTRAINT stop_code_uk UNIQUE,
  name text NOT NULL
);

-- The N:M between lines and stops is a concept: the line's itinerary, with a position.
CREATE TABLE line_stop (
  line_id  uuid NOT NULL CONSTRAINT line_stop_line_id_fk REFERENCES line (id),
  id       uuid NOT NULL DEFAULT uuidv7(),
  stop_id  uuid NOT NULL CONSTRAINT line_stop_stop_id_fk REFERENCES stop (id),
  position integer NOT NULL CONSTRAINT line_stop_position_ck CHECK (position > 0),
  CONSTRAINT line_stop_pk PRIMARY KEY (line_id, id),
  CONSTRAINT line_stop_id_uk UNIQUE (id),
  CONSTRAINT line_stop_line_position_u UNIQUE (line_id, position)
);

CREATE TABLE bus (
  id     uuid CONSTRAINT bus_pk PRIMARY KEY DEFAULT uuidv7(),
  plate  text NOT NULL CONSTRAINT bus_plate_uk UNIQUE,
  places integer NOT NULL CONSTRAINT bus_places_ck CHECK (places > 0)
);

CREATE TABLE driver (
  id            uuid CONSTRAINT driver_pk PRIMARY KEY DEFAULT uuidv7(),
  employee_code text NOT NULL CONSTRAINT driver_employee_code_uk UNIQUE,
  full_name     text NOT NULL
);

CREATE TABLE trip (
  id         uuid CONSTRAINT trip_pk PRIMARY KEY DEFAULT uuidv7(),
  line_id    uuid NOT NULL CONSTRAINT trip_line_id_fk REFERENCES line (id),
  bus_id     uuid NOT NULL CONSTRAINT trip_bus_id_fk REFERENCES bus (id),
  driver_id  uuid NOT NULL CONSTRAINT trip_driver_id_fk REFERENCES driver (id),
  departs_at timestamptz NOT NULL,
  CONSTRAINT trip_bus_departs_u UNIQUE (bus_id, departs_at)
);

-- FACTUAL. Not checked by these constraints: that stop_id is one of the stops of the trip's line
-- (it needs the trip's line and line_stop together). It is checked by the application that records boardings.
CREATE TABLE validation (
  id           uuid CONSTRAINT validation_pk PRIMARY KEY DEFAULT uuidv7(),
  card_number  text NOT NULL,
  trip_id      uuid NOT NULL CONSTRAINT validation_trip_id_fk REFERENCES trip (id),
  stop_id      uuid NOT NULL CONSTRAINT validation_stop_id_fk REFERENCES stop (id),
  validated_at timestamptz NOT NULL
);""",
     "rubric": [
         "Lines and stops are tables with unique codes.", "The line's itinerary is a table of its own (line, stop, position).",
         "Position unique within a line; the same stop may appear on many lines.", "Buses with unique plates and places > 0; drivers.",
         "Trips reference line, bus and driver; a bus cannot start two trips at the same time.",
         "Validations reference the trip and the stop and store the card number and time.",
         "The 'stop belongs to the line' rule is discussed (comment) or enforced (composite key through line_stop).",
         "Primary keys, foreign keys, NOT NULL, named constraints.",
     ],
     "explanation": "The many-to-many between lines and stops is a concept with its own attribute (position). The boarding-stop rule crosses two paths (trip → line and stop → line_stop): a plain foreign key cannot see it."},

    # ================================================================ 9. bike sharing
    {"id": "bikes", "title": "Bike sharing", "level": "intermediate",
     "statement": """
       A city runs a bike-sharing service.

       - **Stations** have a code, a name and a number of docks (more than 0). **Bikes** have a frame number printed on the
         frame and a type (`mechanical` or `electric`). A bike may be retired; retired bikes stay in the system with the
         retirement date.
       - **Users** have a card number, a name and an email (unique). Each user has one **subscription plan** (code, name,
         price per minute). Plan prices change; a ride keeps the price per minute that applied when it started.
       - A **ride** is a user taking one bike from a start station at a start time. When the bike is returned, the ride records
         the end station and the end time (empty until then). A ride cannot end before it starts.
       - Rule: a bike cannot be on two open rides at once. Enforce it if you can.
       """,
     "deliverable": DELIVERABLE,
     "concepts": {
         "station": {"synonyms": ["dock_station", "docking_station"], "attrs": {"docks": {"synonyms": ["dock_count", "capacity", "num_docks"]}}},
         "bike": {"synonyms": ["bicycle", "cycle", "vehicle"], "attrs": {"frame_number": {"synonyms": ["frame_no", "serial", "code", "frame"]},
                  "type": {"synonyms": ["kind", "bike_type"]}, "retired_on": {"synonyms": ["retired", "retired_at", "decommissioned_on"]}}},
         "plan": {"synonyms": ["subscription_plan", "tariff", "subscription"], "attrs": {"price_per_minute": {"synonyms": ["price", "minute_price", "rate"]}}},
         "app_user": {"synonyms": ["user", "rider", "customer", "member", "users"], "attrs": {"email": {"synonyms": EMAIL},
                      "card_number": {"synonyms": ["card", "card_no"]}}},
         "ride": {"synonyms": ["trip", "rental", "journey"],
                  "attrs": {"started_at": {"synonyms": ["start", "starts_at", "start_time"]}, "ended_at": {"synonyms": ["end", "ends_at", "end_time"]},
                            "price_per_minute": {"synonyms": ["price", "minute_price", "rate"]}}},
     },
     "checks": [
         T("station"), T("bike"), T("plan"), T("app_user"), T("ride"),
         REJ("station", {"docks": 0}, "A station with 0 docks is refused"),
         UQ("bike", {"frame_number": "F-1"}, "Frame numbers are unique"), REJ("bike", {"type": "scooter"}, "An unknown bike type is refused"),
         NUL("bike.retired_on", "Bikes in service have no retirement date"),
         UQ("app_user", {"email": "u@bike.es"}, "User emails are unique"), FK("app_user", "plan"),
         FK("ride", "bike"), FK("ride", "app_user"),
         NN("ride.price_per_minute", "The ride stores its price per minute"),
         NUL("ride.ended_at", "An open ride has no end time"),
         ORD("ride", "started_at", "ended_at", "A ride cannot end before it starts"),
         MAN("The design prevents a bike from being on two open rides (a partial unique index) or names the rule as not enforced"),
     ],
     "reference": """CREATE TABLE station (
  id    uuid CONSTRAINT station_pk PRIMARY KEY DEFAULT uuidv7(),
  code  text NOT NULL CONSTRAINT station_code_uk UNIQUE,
  name  text NOT NULL,
  docks integer NOT NULL CONSTRAINT station_docks_ck CHECK (docks > 0)
);

CREATE TABLE bike (
  id           uuid CONSTRAINT bike_pk PRIMARY KEY DEFAULT uuidv7(),
  frame_number text NOT NULL CONSTRAINT bike_frame_number_uk UNIQUE,
  type         text NOT NULL CONSTRAINT bike_type_ck CHECK (type IN ('mechanical', 'electric')),
  retired_on   date
);

CREATE TABLE plan (
  id               uuid CONSTRAINT plan_pk PRIMARY KEY DEFAULT uuidv7(),
  code             text NOT NULL CONSTRAINT plan_code_uk UNIQUE,
  name             text NOT NULL,
  price_per_minute numeric(6, 3) NOT NULL CONSTRAINT plan_price_ck CHECK (price_per_minute >= 0)
);

CREATE TABLE app_user (
  id          uuid CONSTRAINT app_user_pk PRIMARY KEY DEFAULT uuidv7(),
  card_number text NOT NULL CONSTRAINT app_user_card_number_uk UNIQUE,
  full_name   text NOT NULL,
  email       text NOT NULL CONSTRAINT app_user_email_u UNIQUE,
  plan_id     uuid NOT NULL CONSTRAINT app_user_plan_id_fk REFERENCES plan (id)
);

-- FACTUAL with an appendix (the return). The price per minute is COPIED at the start.
CREATE TABLE ride (
  id               uuid CONSTRAINT ride_pk PRIMARY KEY DEFAULT uuidv7(),
  app_user_id      uuid NOT NULL CONSTRAINT ride_app_user_id_fk REFERENCES app_user (id),
  bike_id          uuid NOT NULL CONSTRAINT ride_bike_id_fk REFERENCES bike (id),
  start_station_id uuid NOT NULL CONSTRAINT ride_start_station_id_fk REFERENCES station (id),
  started_at       timestamptz NOT NULL,
  end_station_id   uuid CONSTRAINT ride_end_station_id_fk REFERENCES station (id),
  ended_at         timestamptz,
  price_per_minute numeric(6, 3) NOT NULL,
  CONSTRAINT ride_end_ck CHECK (ended_at > started_at),
  CONSTRAINT ride_end_both_ck CHECK ((ended_at IS NULL) = (end_station_id IS NULL))
);

-- A bike can be on at most one open ride: uniqueness over the open rides only.
CREATE UNIQUE INDEX ride_open_bike_u ON ride (bike_id) WHERE ended_at IS NULL;""",
     "rubric": [
         "Stations with docks > 0; bikes with unique frame numbers and a constrained type.", "Retired bikes stay, with the retirement date.",
         "Users with unique card and email, each on a plan.", "Rides reference user, bike and start station; end station and time are nullable.",
         "The ride copies the price per minute.", "End after start; end station and end time present together.",
         "A bike cannot be on two open rides (partial unique index), or the rule is named as not enforced.",
         "Primary keys, foreign keys, NOT NULL, named constraints.",
     ],
     "explanation": "Two foreign keys to the same table (start and end station) are normal. 'At most one open ride per bike' is uniqueness over a subset of rows: a partial unique index."},

    # ================================================================ 10. restaurant
    {"id": "restaurant", "title": "Restaurant orders", "level": "basic",
     "statement": """
       A restaurant wants to record its orders.

       - The dining room has **tables** with a number (unique) and a number of seats (more than 0).
       - The **menu** has dishes with a code, a name and a current price. Prices change several times a year; an order must
         keep the price the customer was charged.
       - **Waiters** have an employee code and a name.
       - An **order** is opened at one table by one waiter at a time, and closed when the bill is paid (empty until then).
       - An order has **lines**, numbered 1, 2, 3... within the order: a dish, a quantity (more than 0) and the unit price
         charged.
       - The manager wants the takings per day and per waiter.
       """,
     "deliverable": DELIVERABLE,
     "concepts": {
         "dining_table": {"synonyms": ["restaurant_table", "table_", "tables", "dinner_table", "seating"],
                          "attrs": {"number": {"synonyms": ["table_number", "table_no", "num"]}, "seats": {"synonyms": ["capacity", "places"]}}},
         "dish": {"synonyms": ["menu_item", "item", "product", "plate", "menu"], "attrs": {"code": {"synonyms": ["dish_code"]}, "price": {"synonyms": ["current_price", "unit_price"]}}},
         "waiter": {"synonyms": ["employee", "staff", "server"], "attrs": {}},
         "customer_order": {"synonyms": ["order", "orders", "bill", "ticket", "check"],
                            "attrs": {"opened_at": {"synonyms": ["opened", "created_at", "open_at"]}, "closed_at": {"synonyms": ["closed", "paid_at", "close_at"]}}},
         "order_line": {"synonyms": ["line", "order_item", "bill_line", "item_line", "order_lines"],
                        "attrs": {"line_no": {"synonyms": ["line_number", "number", "position", "seq"]}, "quantity": {"synonyms": ["qty", "amount", "units"]},
                                  "unit_price": {"synonyms": ["price", "price_charged", "charged_price"]}}},
     },
     "checks": [
         T("dining_table"), T("dish"), T("waiter"), T("customer_order"), T("order_line"),
         UQ("dining_table", {"number": 7}, "Table numbers are unique"), REJ("dining_table", {"seats": 0}, "A table with 0 seats is refused"),
         UQ("dish", {"code": "D-1"}, "Dish codes are unique"),
         FK("customer_order", "dining_table"), FK("customer_order", "waiter"),
         NUL("customer_order.closed_at", "An open order has no closing time"),
         ORD("customer_order", "opened_at", "closed_at", "An order cannot close before it opens"),
         FK("order_line", "customer_order"), PKP("order_line", "customer_order", "A line's key includes its order"),
         UQS("order_line", "customer_order", {"line_no": 1}, "Line numbers are unique within an order"),
         FK("order_line", "dish"), REJ("order_line", {"quantity": 0}, "Quantity 0 is refused"),
         NN("order_line.unit_price", "The line stores the price charged"),
     ],
     "reference": """CREATE TABLE dining_table (
  id     uuid CONSTRAINT dining_table_pk PRIMARY KEY DEFAULT uuidv7(),
  number integer NOT NULL CONSTRAINT dining_table_number_uk UNIQUE,
  seats  integer NOT NULL CONSTRAINT dining_table_seats_ck CHECK (seats > 0)
);

-- ACTUAL: today's menu price.
CREATE TABLE dish (
  id    uuid CONSTRAINT dish_pk PRIMARY KEY DEFAULT uuidv7(),
  code  text NOT NULL CONSTRAINT dish_code_uk UNIQUE,
  name  text NOT NULL,
  price numeric(7, 2) NOT NULL CONSTRAINT dish_price_ck CHECK (price >= 0)
);

CREATE TABLE waiter (
  id            uuid CONSTRAINT waiter_pk PRIMARY KEY DEFAULT uuidv7(),
  employee_code text NOT NULL CONSTRAINT waiter_employee_code_uk UNIQUE,
  full_name     text NOT NULL
);

-- FACTUAL with an appendix (closed_at).
CREATE TABLE customer_order (
  id              uuid CONSTRAINT customer_order_pk PRIMARY KEY DEFAULT uuidv7(),
  dining_table_id uuid NOT NULL CONSTRAINT customer_order_dining_table_id_fk REFERENCES dining_table (id),
  waiter_id       uuid NOT NULL CONSTRAINT customer_order_waiter_id_fk REFERENCES waiter (id),
  opened_at       timestamptz NOT NULL,
  closed_at       timestamptz,
  CONSTRAINT customer_order_closed_ck CHECK (closed_at >= opened_at)
);

-- EXISTENTIAL to the order. unit_price is COPIED from the menu.
CREATE TABLE order_line (
  customer_order_id uuid NOT NULL CONSTRAINT order_line_customer_order_id_fk REFERENCES customer_order (id),
  id                uuid NOT NULL DEFAULT uuidv7(),
  line_no           integer NOT NULL CONSTRAINT order_line_line_no_ck CHECK (line_no > 0),
  dish_id           uuid NOT NULL CONSTRAINT order_line_dish_id_fk REFERENCES dish (id),
  quantity          integer NOT NULL CONSTRAINT order_line_quantity_ck CHECK (quantity > 0),
  unit_price        numeric(7, 2) NOT NULL CONSTRAINT order_line_unit_price_ck CHECK (unit_price >= 0),
  CONSTRAINT order_line_pk PRIMARY KEY (customer_order_id, id),
  CONSTRAINT order_line_id_uk UNIQUE (id),
  CONSTRAINT order_line_order_line_no_u UNIQUE (customer_order_id, line_no)
);""",
     "rubric": [
         "Tables (unique number, seats > 0), dishes (unique code, current price), waiters.",
         "Orders reference table and waiter; closing time nullable and not before opening.",
         "Order lines are existential to the order, numbered within it.", "Lines reference the dish and copy the unit price charged.",
         "Quantity > 0.", "Takings are derived (sum of lines), not stored.", "Primary keys, foreign keys, NOT NULL, named constraints.",
     ],
     "explanation": "The classic invoice pattern: an order with existential lines that copy the price."},

    # ================================================================ 11. conference
    {"id": "conference", "title": "A conference with talks and registrations", "level": "exam",
     "statement": """
       An association organises technical conferences.

       - **Venues** have a code and a city. Each venue has **rooms** with a name (unique within the venue, for example
         *Room A*) and a capacity (more than 0).
       - An **event** has a code, a title, a venue, a start date and an end date (not before the start).
       - An event has **talks**: a title, a start time and a room. **Speakers** (email, name) give talks; a talk can have several
         speakers and a speaker can give several talks.
       - **Attendees** (email, name) **register** for events. An attendee registers for an event at most once. A registration
         records when it was made and the price paid (prices depend on the date of purchase).
       - Rule: a talk's room must belong to its event's venue. Say whether your tables check it.
       """,
     "deliverable": DELIVERABLE,
     "concepts": {
         "venue": {"synonyms": ["location", "site"], "attrs": {}},
         "room": {"synonyms": ["hall", "auditorium"], "attrs": {"name": {"synonyms": ["room_name"]}, "capacity": {"synonyms": ["seats", "places"]}}},
         "event": {"synonyms": ["conference", "edition"], "attrs": {"starts_on": {"synonyms": ["start_date", "start_on", "starts"]},
                   "ends_on": {"synonyms": ["end_date", "end_on", "ends"]}}},
         "talk": {"synonyms": ["session", "presentation", "lecture"], "attrs": {}},
         "speaker": {"synonyms": ["presenter", "lecturer"], "attrs": {"email": {"synonyms": EMAIL}}},
         "talk_speaker": {"synonyms": ["speaker_talk", "talk_speakers", "presentation_speaker", "gives"], "attrs": {}},
         "attendee": {"synonyms": ["participant", "delegate", "visitor"], "attrs": {"email": {"synonyms": EMAIL}}},
         "registration": {"synonyms": ["ticket", "enrolment", "booking", "inscription"],
                          "attrs": {"price_paid": {"synonyms": ["price", "amount", "paid", "amount_paid"]}}},
     },
     "checks": [
         T("venue"), T("room"), T("event"), T("talk"), T("speaker"), T("talk_speaker"), T("attendee"), T("registration"),
         FK("room", "venue"), PKP("room", "venue"),
         UQS("room", "venue", {"name": "Room A"}, "Room names are unique within a venue"),
         REJ("room", {"capacity": 0}, "A room with capacity 0 is refused"),
         FK("event", "venue"), ORD("event", "starts_on", "ends_on", "An event cannot end before it starts"),
         FK("talk", "event"), FK("talk", "room"),
         FK("talk_speaker", "talk"), FK("talk_speaker", "speaker"),
         UQ("talk_speaker", {}, "A speaker is linked to a talk only once", trust="partial"),
         UQ("speaker", {"email": "s@conf.org"}, "Speaker emails are unique"), UQ("attendee", {"email": "a@conf.org"}, "Attendee emails are unique"),
         FK("registration", "event"), FK("registration", "attendee"),
         UQ("registration", {}, "An attendee registers for an event at most once", trust="partial"),
         NN("registration.price_paid", "The registration stores the price paid"),
         MAN("The 'room belongs to the event's venue' rule is enforced (talk carries venue_id with a composite foreign key to room) or named as not checked"),
     ],
     "reference": """CREATE TABLE venue (
  id   uuid CONSTRAINT venue_pk PRIMARY KEY DEFAULT uuidv7(),
  code text NOT NULL CONSTRAINT venue_code_uk UNIQUE,
  city text NOT NULL
);

-- EXISTENTIAL to the venue.
CREATE TABLE room (
  venue_id uuid NOT NULL CONSTRAINT room_venue_id_fk REFERENCES venue (id),
  id       uuid NOT NULL DEFAULT uuidv7(),
  name     text NOT NULL,
  capacity integer NOT NULL CONSTRAINT room_capacity_ck CHECK (capacity > 0),
  CONSTRAINT room_pk PRIMARY KEY (venue_id, id),
  CONSTRAINT room_id_uk UNIQUE (id),
  CONSTRAINT room_venue_name_u UNIQUE (venue_id, name)
);

CREATE TABLE event (
  id        uuid CONSTRAINT event_pk PRIMARY KEY DEFAULT uuidv7(),
  code      text NOT NULL CONSTRAINT event_code_uk UNIQUE,
  title     text NOT NULL,
  venue_id  uuid NOT NULL CONSTRAINT event_venue_id_fk REFERENCES venue (id),
  starts_on date NOT NULL,
  ends_on   date NOT NULL,
  CONSTRAINT event_dates_ck CHECK (ends_on >= starts_on),
  CONSTRAINT event_id_venue_u UNIQUE (id, venue_id)   -- target for talk's composite foreign key
);

-- The talk carries its event's venue, so two composite foreign keys make the room belong to that venue.
CREATE TABLE talk (
  id        uuid CONSTRAINT talk_pk PRIMARY KEY DEFAULT uuidv7(),
  event_id  uuid NOT NULL,
  venue_id  uuid NOT NULL,
  room_id   uuid NOT NULL,
  title     text NOT NULL,
  starts_at timestamptz NOT NULL,
  CONSTRAINT talk_event_fk FOREIGN KEY (event_id, venue_id) REFERENCES event (id, venue_id),
  CONSTRAINT talk_room_fk FOREIGN KEY (venue_id, room_id) REFERENCES room (venue_id, id)
);

CREATE TABLE speaker (
  id        uuid CONSTRAINT speaker_pk PRIMARY KEY DEFAULT uuidv7(),
  email     text NOT NULL CONSTRAINT speaker_email_uk UNIQUE,
  full_name text NOT NULL
);

-- N:M between talks and speakers.
CREATE TABLE talk_speaker (
  talk_id    uuid NOT NULL CONSTRAINT talk_speaker_talk_id_fk REFERENCES talk (id),
  speaker_id uuid NOT NULL CONSTRAINT talk_speaker_speaker_id_fk REFERENCES speaker (id),
  CONSTRAINT talk_speaker_pk PRIMARY KEY (talk_id, speaker_id)
);

CREATE TABLE attendee (
  id        uuid CONSTRAINT attendee_pk PRIMARY KEY DEFAULT uuidv7(),
  email     text NOT NULL CONSTRAINT attendee_email_uk UNIQUE,
  full_name text NOT NULL
);

-- FACTUAL. price_paid is what this attendee paid (it depends on the purchase date).
CREATE TABLE registration (
  id            uuid CONSTRAINT registration_pk PRIMARY KEY DEFAULT uuidv7(),
  event_id      uuid NOT NULL CONSTRAINT registration_event_id_fk REFERENCES event (id),
  attendee_id   uuid NOT NULL CONSTRAINT registration_attendee_id_fk REFERENCES attendee (id),
  registered_at timestamptz NOT NULL,
  price_paid    numeric(8, 2) NOT NULL CONSTRAINT registration_price_paid_ck CHECK (price_paid >= 0),
  CONSTRAINT registration_event_attendee_u UNIQUE (event_id, attendee_id)
);""",
     "rubric": [
         "Rooms are existential to the venue; room names unique within a venue; capacity > 0.", "Events reference a venue; end not before start.",
         "Talks reference the event and a room.", "Talks and speakers are N:M through a table with a composite key.",
         "Speakers and attendees with unique emails.", "Registrations: one per attendee and event, with the price paid copied.",
         "The room-in-venue rule is enforced with composite keys or named in a comment (the 'diamond').",
         "Primary keys, foreign keys, NOT NULL, named constraints.",
     ],
     "explanation": "A diamond: a talk reaches a venue through its event and through its room. Carrying venue_id in the talk with two composite foreign keys forces both paths to agree; otherwise it must be named as an unchecked rule."},

    # ================================================================ 12. vet clinic
    {"id": "vet", "title": "A veterinary clinic", "level": "basic",
     "statement": """
       A veterinary clinic wants a database.

       - **Owners** have a national ID (unique), a name and a phone number.
       - **Pets** have a name, a species (`dog`, `cat`, `rabbit`, `bird`, `other`), a birth date if known, and a microchip
         number when they have one (unique when present). Each pet has one owner.
       - **Vets** have a licence number and a name.
       - A **visit** is a pet seen by a vet at a time, with a reason and, if measured, the pet's weight in kg (more than 0).
       - During a visit the vet may give **vaccinations**: which vaccine (from the clinic's list: code, name), the batch
         number and the date the next dose is due (if any). A vaccine is given at most once per visit.
       """,
     "deliverable": DELIVERABLE,
     "concepts": {
         "owner": {"synonyms": ["client", "customer", "person"], "attrs": {"national_id": {"synonyms": ["dni", "nif", "id_number"]}}},
         "pet": {"synonyms": ["animal", "patient"], "attrs": {"species": {"synonyms": ["kind", "type", "animal_type"]},
                 "microchip": {"synonyms": ["chip", "microchip_number", "chip_number", "microchip_no"]},
                 "birth_date": {"synonyms": ["born_on", "date_of_birth", "dob", "birthdate"]}}},
         "vet": {"synonyms": ["veterinarian", "doctor"], "attrs": {"licence_no": {"synonyms": ["license_no", "licence", "license", "licence_number"]}}},
         "visit": {"synonyms": ["consultation", "appointment"], "attrs": {"weight_kg": {"synonyms": ["weight", "kg"]}}},
         "vaccine": {"synonyms": ["vaccine_type", "vaccine_catalogue"], "attrs": {}},
         "vaccination": {"synonyms": ["vaccine_given", "immunisation", "immunization", "dose"], "attrs": {"next_due_on": {"synonyms": ["next_dose_on", "next_due", "next_dose", "due_on"]}}},
     },
     "checks": [
         T("owner"), T("pet"), T("vet"), T("visit"), T("vaccine"), T("vaccination"),
         UQ("owner", {"national_id": "12345678Z"}, "Owner national IDs are unique"),
         FK("pet", "owner"), REJ("pet", {"species": "dragon"}, "An unknown species is refused"),
         NUL("pet.birth_date", "Birth date is optional"), NUL("pet.microchip", "Microchip is optional"),
         UQ("pet", {"microchip": "941000012345678"}, "Two pets cannot share a microchip number"),
         UQ("vet", {"licence_no": "V-1"}, "Vet licence numbers are unique"),
         FK("visit", "pet"), FK("visit", "vet"), NUL("visit.weight_kg", "Weight is optional"),
         REJ("visit", {"weight_kg": 0}, "A weight of 0 kg is refused"),
         FK("vaccination", "visit"), FK("vaccination", "vaccine"),
         UQ("vaccination", {}, "A vaccine is given at most once per visit", trust="partial"),
         NUL("vaccination.next_due_on", "The next due date is optional"),
     ],
     "reference": """CREATE TABLE owner (
  id          uuid CONSTRAINT owner_pk PRIMARY KEY DEFAULT uuidv7(),
  national_id text NOT NULL CONSTRAINT owner_national_id_uk UNIQUE,
  full_name   text NOT NULL,
  phone       text NOT NULL
);

CREATE TABLE pet (
  id         uuid CONSTRAINT pet_pk PRIMARY KEY DEFAULT uuidv7(),
  owner_id   uuid NOT NULL CONSTRAINT pet_owner_id_fk REFERENCES owner (id),
  name       text NOT NULL,
  species    text NOT NULL CONSTRAINT pet_species_ck CHECK (species IN ('dog', 'cat', 'rabbit', 'bird', 'other')),
  birth_date date,
  microchip  text CONSTRAINT pet_microchip_u UNIQUE
);

CREATE TABLE vet (
  id         uuid CONSTRAINT vet_pk PRIMARY KEY DEFAULT uuidv7(),
  licence_no text NOT NULL CONSTRAINT vet_licence_no_uk UNIQUE,
  full_name  text NOT NULL
);

-- FACTUAL.
CREATE TABLE visit (
  id         uuid CONSTRAINT visit_pk PRIMARY KEY DEFAULT uuidv7(),
  pet_id     uuid NOT NULL CONSTRAINT visit_pet_id_fk REFERENCES pet (id),
  vet_id     uuid NOT NULL CONSTRAINT visit_vet_id_fk REFERENCES vet (id),
  visited_at timestamptz NOT NULL,
  reason     text NOT NULL,
  weight_kg  numeric(6, 2) CONSTRAINT visit_weight_kg_ck CHECK (weight_kg > 0)
);

CREATE TABLE vaccine (
  id   uuid CONSTRAINT vaccine_pk PRIMARY KEY DEFAULT uuidv7(),
  code text NOT NULL CONSTRAINT vaccine_code_uk UNIQUE,
  name text NOT NULL
);

-- EXISTENTIAL to the visit.
CREATE TABLE vaccination (
  visit_id    uuid NOT NULL CONSTRAINT vaccination_visit_id_fk REFERENCES visit (id),
  id          uuid NOT NULL DEFAULT uuidv7(),
  vaccine_id  uuid NOT NULL CONSTRAINT vaccination_vaccine_id_fk REFERENCES vaccine (id),
  batch_no    text NOT NULL,
  next_due_on date,
  CONSTRAINT vaccination_pk PRIMARY KEY (visit_id, id),
  CONSTRAINT vaccination_id_uk UNIQUE (id),
  CONSTRAINT vaccination_visit_vaccine_u UNIQUE (visit_id, vaccine_id)
);""",
     "rubric": [
         "Owners with a unique national ID.", "Pets reference their owner; species constrained; birth date and microchip optional, microchip unique.",
         "Vets with unique licence numbers.", "Visits reference pet and vet; weight optional and > 0.",
         "Vaccinations are existential to the visit, reference the vaccine, record batch and next due date.",
         "A vaccine at most once per visit.", "Primary keys, foreign keys, NOT NULL, named constraints.",
     ],
     "explanation": "A good warm-up: optional-but-unique values (microchip), a constrained list (species) and an existential child (vaccination)."},
]

# Practice exercises that open each case in the design workspace.
_UNIT = 5
EXERCISES = [
    {"id": f"D-{i + 1:02d}", "kind": "design", "case": c["id"], "unit": _UNIT, "topic": "Database design",
     "level": c["level"], "title": c["title"], "dataset": "empty", "hints": [
         "List the things the organisation talks about (nouns) and decide which are tables.",
         "For each table, decide its nature (actual, factual, historical) and whether it is existential to a parent.",
         "Write keys first (uuid id + business identifier as UNIQUE), then foreign keys, NOT NULL, CHECKs, and comments for the rules you cannot check."],
     "wrong": [], "mistakes": [], "alternatives": [], "essential": True,
     "explanation": c["explanation"], "ref": c.get("source", "Units 5–7 — design")}
    for i, c in enumerate(DESIGN_CASES)
]
