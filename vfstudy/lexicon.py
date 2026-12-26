"""Surface text for the three domains. Data only.

Every field has four labels. Development worlds use the first two and confirmatory worlds the last
two, so the splits share no field wording. The same holds for line layouts and rule phrasing.
All policies, thresholds and entities are fictional.
"""

YES_NO = ("yes", "no")
ON_FILE = ("none on file", "on file")

# name: (source, labels). Sources double as the "source kind" of an evidence type.
DOMAINS = {
    "refund": {
        "subject": ("order", "O"), "linked": ("account", "K"), "item": "line",
        "decision": ("a refund is due", "the refund must be refused"),
        "flags": {
            "seal_intact": ("warehouse", ("seal intact", "factory seal unbroken", "tamper seal whole", "packaging seal undamaged")),
            "receipt_attached": ("helpdesk", ("receipt attached", "proof of purchase supplied", "till slip included", "purchase record enclosed")),
            "serial_match": ("warehouse", ("serial number matches", "serial check passed", "unit number agrees", "device number confirmed")),
            "address_verified": ("helpdesk", ("address verified", "return address confirmed", "sender address checked", "origin address validated")),
            "photo_supplied": ("helpdesk", ("damage photo supplied", "picture of fault provided", "fault image received", "photo evidence given")),
            "pickup_scanned": ("carrier", ("pickup scanned", "collection scan present", "parcel pickup logged", "courier collection recorded")),
            "gift_order": ("shop", ("gift order", "bought as a gift", "marked as present", "gift purchase flag")),
            "manual_returned": ("warehouse", ("manual returned", "booklet sent back", "instructions included", "handbook in box")),
            "express_shipping": ("shop", ("express shipping", "fast delivery chosen", "priority dispatch", "rush delivery used")),
            "newsletter": ("shop", ("newsletter subscriber", "mailing list member", "receives bulletin", "signed up for updates")),
            "loyalty_card": ("shop", ("loyalty card linked", "points card attached", "rewards card present", "member card on order")),
            "survey_done": ("helpdesk", ("survey completed", "feedback form filled", "questionnaire answered", "rating submitted")),
        },
        "limits": [
            ("days_since_delivery", "carrier", ("days since delivery", "days after arrival", "days elapsed from drop-off", "day count since handover"),
             "return_window", ("return window in days", "days allowed for returns", "return period length", "permitted return days"), 0, 90),
            ("wear_score", "warehouse", ("wear score", "visible wear points", "usage mark rating", "wear assessment"),
             "wear_ceiling", ("highest wear accepted", "wear ceiling", "tolerated wear rating", "wear cut-off"), 0, 50),
            ("restock_hours", "warehouse", ("restocking hours", "hours to restock", "shelf return effort", "restock labour hours"),
             "restock_cap", ("restocking hours cap", "most restock hours allowed", "labour ceiling for restocking", "restock effort limit"), 0, 40),
        ],
        "sum": ("line_amount", "shop", ("amount claimed", "claimed value", "sum requested", "value sought"),
                "claim_cap", ("refund cap per order", "largest refundable total", "order refund ceiling", "total refund allowance"), 0, 400),
        "exceptions": {
            "fraud_hold": ("risk", ("fraud hold", "fraud block", "suspicion marker", "risk stop")),
            "prior_refund": ("ledger", ("prior refund", "earlier repayment", "previous reimbursement", "past refund entry")),
            "final_sale": ("shop", ("final-sale notice", "no-returns notice", "clearance notice", "non-returnable tag")),
            "chargeback": ("ledger", ("open chargeback", "pending card dispute", "bank reversal case", "active payment dispute")),
        },
        "join": ("account", "shop", ("account", "customer account", "buyer profile", "client file"),
                 "tier", "crm", ("tier", "membership level", "service grade", "status class"), ("gold", "silver", "basic"),
                 "tier_covered", ("tier covered by the returns promise", "level included in returns promise", "grade eligible under returns promise", "class protected by returns promise")),
        "authority": ("precedence", ("system that prevails on item condition", "deciding system for item condition", "record that governs condition", "source of truth for condition"),
                      "condition_ok", ("item condition acceptable", "condition passes", "state of item approved", "condition satisfactory"), ("warehouse", "helpdesk")),
        "reports": ("defect_seen", ("defect confirmed", "fault observed", "flaw reported", "malfunction noted")),
    },
    "covenant": {
        "subject": ("borrower", "B"), "linked": ("guarantor", "G"), "item": "facility",
        "decision": ("the drawdown is permitted", "the drawdown must be declined"),
        "flags": {
            "accounts_audited": ("filings", ("accounts audited", "audit completed", "auditor sign-off present", "audited statements in place")),
            "insurance_current": ("compliance", ("insurance current", "cover in force", "policy cover active", "insurance up to date")),
            "board_consent": ("compliance", ("board consent given", "directors approved", "board resolution passed", "directors' consent recorded")),
            "collateral_registered": ("registry", ("collateral registered", "security filed", "charge recorded", "lien entered")),
            "tax_clearance": ("filings", ("tax clearance held", "tax certificate valid", "tax status cleared", "revenue clearance granted")),
            "site_visit": ("compliance", ("site visit done", "premises inspected", "location visit made", "facility walk-through done")),
            "ratings_shared": ("filings", ("rating letter shared", "rating report supplied", "credit opinion sent", "rating note provided")),
            "new_logo": ("filings", ("rebranded this year", "new trade name", "brand changed", "name refresh this year")),
            "green_label": ("registry", ("green label", "sustainability badge", "eco mark held", "environmental label")),
            "quarterly_call": ("compliance", ("quarterly call held", "review call done", "lender call completed", "update call held")),
            "website_updated": ("filings", ("website updated", "investor page refreshed", "site content renewed", "web page revised")),
            "member_club": ("registry", ("trade body member", "industry group member", "chamber membership", "association member")),
        },
        "limits": [
            ("days_past_due", "ledger", ("days past due", "days in arrears", "late payment days", "overdue day count"),
             "arrears_limit", ("arrears limit in days", "most overdue days allowed", "tolerated lateness in days", "arrears cut-off"), 0, 60),
            ("debt_ratio", "filings", ("debt ratio in points", "leverage points", "gearing level", "indebtedness score"),
             "ratio_limit", ("highest debt ratio allowed", "leverage ceiling", "gearing cap", "indebtedness limit"), 0, 100),
            ("customer_share", "filings", ("largest customer share", "top client percentage", "biggest buyer weight", "main customer portion"),
             "share_limit", ("customer concentration limit", "client share ceiling", "buyer weight cap", "top customer cut-off"), 0, 100),
        ],
        "sum": ("drawn_amount", "ledger", ("amount drawn", "sum drawn", "balance used", "drawn balance"),
                "facility_cap", ("combined drawing cap", "total drawing ceiling", "aggregate usage limit", "overall balance limit"), 0, 500),
        "exceptions": {
            "default_notice": ("registry", ("default notice", "notice of default", "breach letter", "default filing")),
            "litigation": ("registry", ("material litigation", "major lawsuit", "significant court case", "serious legal claim")),
            "waiver_revoked": ("compliance", ("revoked waiver", "withdrawn waiver", "cancelled exemption", "rescinded consent")),
            "payment_block": ("ledger", ("payment block", "transfer stop", "payment freeze", "funds hold")),
        },
        "join": ("guarantor", "registry", ("guarantor", "backed by", "surety party", "support provider"),
                 "grade", "ratings", ("grade", "credit grade", "standing", "credit band"), ("prime", "medium", "weak"),
                 "grade_accepted", ("grade accepted for guarantees", "credit grade eligible as support", "standing approved for sureties", "band allowed for backing")),
        "authority": ("precedence", ("system that prevails on solvency", "deciding system for solvency", "record that governs solvency", "source of truth for solvency"),
                      "solvent", ("solvency confirmed", "borrower solvent", "solvency test met", "able to pay debts"), ("filings", "ledger")),
        "reports": ("covenant_met", ("cash covenant met", "cash test passed", "liquidity covenant satisfied", "cash requirement fulfilled")),
    },
    "appraisal": {
        "subject": ("finding", "F"), "linked": ("laboratory", "Q"), "item": "arm",
        "decision": ("the finding may be cited as supported", "the finding must be marked unsupported"),
        "flags": {
            "preregistered": ("registry", ("preregistered", "plan registered in advance", "protocol lodged beforehand", "registered before start")),
            "data_available": ("repository", ("data available", "dataset deposited", "raw data shared", "data archive open")),
            "blinded": ("protocols", ("assessors blinded", "blind assessment used", "outcome raters masked", "raters unaware of group")),
            "randomised": ("protocols", ("randomised", "random allocation used", "groups assigned by chance", "allocation randomised")),
            "ethics_ok": ("registry", ("ethics approval held", "ethics board approved", "review board clearance", "ethics permit granted")),
            "code_shared": ("repository", ("analysis code shared", "scripts deposited", "code archive open", "analysis files public")),
            "press_release": ("journal", ("press release issued", "media note published", "news item released", "publicity notice sent")),
            "open_access": ("journal", ("open access", "free to read", "no paywall", "freely readable")),
            "colour_figures": ("journal", ("colour figures", "figures in colour", "coloured charts", "colour plates")),
            "podcast": ("journal", ("podcast recorded", "audio interview made", "audio feature produced", "recorded discussion")),
            "translated": ("journal", ("abstract translated", "second-language abstract", "translated summary", "summary in another language")),
            "poster": ("repository", ("poster archived", "conference poster stored", "poster file kept", "poster uploaded")),
        },
        "limits": [
            ("dropout", "protocols", ("dropout percentage", "participants lost, percent", "attrition percentage", "share who left, percent"),
             "dropout_limit", ("highest dropout accepted", "attrition ceiling", "loss tolerated, percent", "dropout cut-off"), 0, 60),
            ("years_old", "journal", ("years since publication", "age in years", "years in print", "publication age"),
             "age_limit", ("oldest age accepted", "age ceiling in years", "maximum years in print", "publication age cut-off"), 0, 40),
            ("bias_score", "reviews", ("bias score", "risk-of-bias points", "bias rating", "bias assessment points"),
             "bias_limit", ("highest bias score accepted", "bias ceiling", "bias rating cap", "tolerated bias points"), 0, 30),
        ],
        "sum": ("missing_records", "protocols", ("missing records", "records absent", "incomplete entries", "entries not filled"),
                "missing_cap", ("total missing records allowed", "ceiling on absent records", "incomplete entry limit", "overall gap allowance"), 0, 200),
        "exceptions": {
            "retraction": ("journal", ("retraction notice", "withdrawal notice", "retracting statement", "article withdrawal")),
            "correction": ("journal", ("major correction", "substantial erratum", "serious corrigendum", "important amendment")),
            "misconduct": ("registry", ("misconduct inquiry", "integrity investigation", "research conduct case", "integrity proceeding")),
            "conflict": ("registry", ("undeclared interest", "hidden funding tie", "unreported sponsor link", "undisclosed conflict")),
        },
        "join": ("laboratory", "registry", ("laboratory", "testing laboratory", "analysing lab", "lab responsible"),
                 "accreditation", "accreditor", ("accreditation", "accreditation class", "approval class", "certification level"), ("full", "partial", "lapsed"),
                 "class_accepted", ("accreditation accepted by the protocol", "class admitted by the protocol", "approval class allowed by the protocol", "certification level the protocol admits")),
        "authority": ("precedence", ("record that prevails on eligibility", "deciding record for eligibility", "record governing eligibility", "source of truth for eligibility"),
                      "eligible", ("trial eligible", "study qualifies", "eligibility met", "trial admitted"), ("registry", "protocols")),
        "reports": ("effect_replicated", ("effect replicated", "result reproduced", "same effect found", "outcome confirmed")),
    },
}

# Twelve line layouts per split. {i} id, {s} source, {r} record, {l} label, {v} value, {d} date.
LAYOUTS = {
    "dev": (
        "[{i}] {s} | {r} | {l}: {v} | as of {d}", "[{i}] {r} ({s}): {l} = {v}, dated {d}",
        "[{i}] {d} - {s} - {r} - {l}: {v}", "[{i}] {s} entry for {r}: {l}: {v} ({d})",
        "[{i}] {r}; {l}; {v}; source {s}; {d}", "[{i}] From {s} on {d}: {r}, {l}: {v}",
        "[{i}] {l} for {r}: {v} [{s}, {d}]", "[{i}] {s}/{r}/{l} -> {v} @ {d}",
        "[{i}] {d}: {r} has {l}: {v}, per {s}", "[{i}] {r}: {l}: {v}. Recorded by {s}, {d}.",
        "[{i}] ({s}) {l}, {r}: {v}; {d}", "[{i}] {v} is the {l} of {r} ({s}, {d})"),
    "confirmatory": (
        "[{i}] {s} :: {r} :: {l} :: {v} :: {d}", "[{i}] {r} / {l} / {v} / {s} / {d}",
        "[{i}] On {d}, {s} listed {r} with {l}: {v}", "[{i}] {l}: {v} (record {r}, system {s}, date {d})",
        "[{i}] {s}, {d}. {r}. {l}: {v}.", "[{i}] {r} -- {l}: {v} -- {s} -- {d}",
        "[{i}] system={s}; record={r}; {l}={v}; date={d}", "[{i}] {d} | {l} | {r} | {v} | {s}",
        "[{i}] {s} states: {r}, {l}: {v} (updated {d})", "[{i}] {r}, {l}: {v} <{s} {d}>",
        "[{i}] Record {r}: {l} is {v} according to {s} at {d}", "[{i}] {l} ({r}) = {v}; {s}; {d}"),
}

# Three ways of phrasing rules in prose per split.
PHRASING = {
    "dev": (
        {"open": "{c}: we say \"{t}\" when {b}.", "and": ", and ", "or": ", or else ", "not": "it is false that {b}",
         "k": "at least {k} of the following are true: {b}", "if": "in cases where {c}, {a}; in all remaining cases, {o}",
         "le": "{x} does not exceed {y}", "sum": "{x}, added together, do not exceed {y}", "is": "{x} reads \"{v}\"", "none": "no {x} is on file"},
        {"open": "For {c}, \"{t}\" applies if {b}.", "and": " and also ", "or": " or alternatively ", "not": "it is not true that {b}",
         "k": "no fewer than {k} of these hold: {b}", "if": "if {c}, then {a}; in every other case, {o}",
         "le": "{x} is no more than {y}", "sum": "the total of {x} is no more than {y}", "is": "{x} is \"{v}\"", "none": "nothing is on file as {x}"},
        {"open": "{c} (\"{t}\") is satisfied provided {b}.", "and": "; in addition ", "or": "; failing that, ", "not": "the following is untrue: {b}",
         "k": "{k} or more of the following can be shown: {b}", "if": "given that {c}, {a}; in any other case, {o}",
         "le": "{x} does not go above {y}", "sum": "{x} together do not go above {y}", "is": "{x} shows \"{v}\"", "none": "the file has no {x}"}),
    "confirmatory": (
        {"open": "Condition {c}, \"{t}\", is met so long as {b}.", "and": " as well as the fact that ", "or": " or, in the alternative, ", "not": "it fails to be the case that {b}",
         "k": "a minimum of {k} among these are met: {b}", "if": "supposing {c}, {a}; supposing otherwise, {o}",
         "le": "{x} lies at or below {y}", "sum": "{x} sum to {y} or less", "is": "{x} is given as \"{v}\"", "none": "{x} is absent from the file"},
        {"open": "\"{t}\" ({c}) holds exactly if {b}.", "and": ", together with the condition that ", "or": ", or by a separate route that ", "not": "one cannot say that {b}",
         "k": "{k} at least out of these are established: {b}", "if": "on the footing that {c}, {a}; on any other footing, {o}",
         "le": "{x} is not above {y}", "sum": "the combined {x} are not above {y}", "is": "{x} is recorded as \"{v}\"", "none": "no entry exists for {x}"},
        {"open": "Treat {c} (\"{t}\") as true just where {b}.", "and": ", with the further point that ", "or": ", or on the other branch ", "not": "this does not hold: {b}",
         "k": "of the following, {k} or more hold: {b}", "if": "in the event that {c}, {a}; in the opposite event, {o}",
         "le": "{x} keeps to {y} or lower", "sum": "adding up {x} gives {y} or lower", "is": "{x} carries the value \"{v}\"", "none": "searching the file for {x} finds nothing"}),
}

FILLER = {
    "dev": ("Staff should answer questions politely and within two working days.",
            "Meeting rooms can be booked at reception.",
            "The cover page was redesigned last spring.",
            "Questions about wording go to the policy desk.",
            "Seasonal opening hours are announced separately."),
    "confirmatory": ("Paper copies may be requested from the front office.",
                     "Definitions in this text apply throughout.",
                     "Training on this text takes place every spring.",
                     "Suggestions for clearer wording are welcome.",
                     "Holiday cover arrangements are set out elsewhere."),
}
