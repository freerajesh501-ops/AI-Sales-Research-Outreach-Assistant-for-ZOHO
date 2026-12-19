from sales_outreach.checks import check_email, check_linkedin, email_body, verify_claims, word_count
from sales_outreach.schemas import Claim, EmailDraft, LinkedInDrafts


def test_word_count_ignores_source_ids():
    assert word_count("Orders arrive on WhatsApp [ACC-1-S3] and the app helps [P3].") == 8


def test_email_body_between_salutation_and_sign_off():
    body = "Hi Nandini,\n\nOne line here.\n\nBest regards,\nAarav Sen"
    assert email_body(body, "Best regards,").strip() == "One line here."


def make_email(body, subject="Faster chemist order capture"):
    return EmailDraft(subject=subject, body=body, facts_used=[], product_lines_used=[])


def failed(checks):
    return {c.name for c in checks if not c.passed}


def test_clean_email_passes(accounts, product):
    body = ("Hi Nandini,\n\nYour chemist orders arrive over WhatsApp [ACC-1-S3]. "
            "The CRM can capture WhatsApp orders directly [P3]. How do branches handle this today?\n\n"
            "Best regards,\nAarav Sen, Account Executive")
    assert failed(check_email(make_email(body), "CONSULTATIVE", "Hi Nandini,", accounts["ACC-1"], product)) == set()


def test_email_problems_are_caught(accounts, product):
    body = ("Dear Nandini,\n\nI hope this email finds you well. You have 420 people [ACC-1-S2], 24 branches [ACC-1-S2], "
            "a 32-member team [ACC-1-S3] and maybe layoffs [ACC-1-S9].\n\nBest regards,\nAarav")
    names = failed(check_email(make_email(body, "A very long subject line that keeps going on"),
                               "FORMAL_BRIEF", "Dear Ms Shah,", accounts["ACC-1"], product))
    assert {"Subject length", "Prospect facts", "Salutation", "Sign-off", "No avoided phrases",
            "No hedging words", "Every cited ID exists"} <= names


def test_anonymous_source_is_never_citable(accounts, product):
    body = "Hi Rohan,\n\nLayoffs are coming [ACC-2-S5].\n\nBest regards,\nAarav"
    assert "No anonymous source cited" in failed(check_email(make_email(body), "CONSULTATIVE", "Hi Rohan,", accounts["ACC-2"], product))


def test_linkedin_limits(accounts, product):
    long_note = "Hi Nandini, " + "x" * 200
    li = LinkedInDrafts(
        v1_connection_note={"text": long_note, "facts_used": []},
        v2_follow_up={"text": "word " * 70, "facts_used": []},
        v3_alt_tone_note={"text": "Hi Nandini, 420 people [ACC-1-S2] and 24 branches [ACC-1-S2]. Worth a call?", "facts_used": []},
    )
    checks = check_linkedin(li, "CONSULTATIVE", accounts["ACC-1"], product)
    assert "V1 length" in failed(checks["V1"])
    assert "V2 length" in failed(checks["V2"])
    assert "V3 prospect facts" in failed(checks["V3"])


def claim(source_id, quote, label="SUPPORTED"):
    return Claim(draft="EMAIL", exact_words="x", source_id=source_id, quote=quote, label=label, reason="r")


def test_verify_claims(accounts, product):
    acc = accounts["ACC-2"]
    result = verify_claims([
        claim("ACC-2-S3", "around 360 employees"),                 # real quote
        claim("ACC-2-S3", "around 400 employees"),                 # invented quote
        claim("ACC-2-S5", "planning big layoffs next quarter"),     # anonymous
        claim("NONE", ""),                                          # no source
        claim("P1", "log visits and orders from a mobile app"),     # product line
    ], acc, product)
    assert [r.label for r in result] == ["SUPPORTED", "UNSUPPORTED", "UNSUPPORTED", "UNSUPPORTED", "SUPPORTED"]
    assert "quote not found" in result[1].note
