from pii import mask_pii


def test_email_is_masked_with_a_numbered_placeholder():
    masked, counts = mask_pii("Contact admin@example.com for access.")

    assert masked == "Contact [EMAIL_1] for access."
    assert counts["email"] == 1
    assert counts["total"] == 1


def test_repeated_values_get_increasing_numbers():
    masked, counts = mask_pii("a@example.com and b@example.org")

    assert "[EMAIL_1]" in masked
    assert "[EMAIL_2]" in masked
    assert counts["email"] == 2


def test_upi_id_is_masked():
    masked, counts = mask_pii("Pay to sham@okhdfcbank please.")

    assert "[UPI_1]" in masked
    assert counts["upi"] == 1


def test_phone_with_country_prefix_is_masked():
    masked, counts = mask_pii("Call +91 9876543210 today.")

    assert "[PHONE_1]" in masked
    assert counts["phone"] == 1


def test_grouped_phone_is_masked():
    masked, counts = mask_pii("Call 98765 43210 today.")

    assert "[PHONE_1]" in masked
    assert counts["phone"] == 1


def test_bare_mobile_number_is_masked():
    masked, counts = mask_pii("Call 9876543210 today.")

    assert "[PHONE_1]" in masked
    assert counts["phone"] == 1


def test_ten_digit_amount_is_not_masked():
    """A rupee amount must survive: masking it corrupts the brief."""

    masked, counts = mask_pii("The budget is ₹9000000000 in total.")

    assert "₹9000000000" in masked
    assert counts["phone"] == 0
    assert counts["total"] == 0


def test_amount_word_before_digits_is_not_masked():
    masked, counts = mask_pii("Total amount 7500000000 rupees.")

    assert "7500000000" in masked
    assert counts["phone"] == 0


def test_urls_are_left_alone():
    text = "Reference: https://example.com/report/2024"
    masked, counts = mask_pii(text)

    assert masked == text
    assert counts["total"] == 0


def test_counts_can_be_reported_to_the_user():
    _, counts = mask_pii(
        "Mail a@example.com, pay bob@okicici, call +91 9876543210"
    )

    assert counts["email"] == 1
    assert counts["upi"] == 1
    assert counts["phone"] == 1
    assert counts["total"] == 3


def test_email_at_the_end_of_a_sentence_is_masked():
    """A full stop after the address used to hide it from the masker."""

    masked, counts = mask_pii("Mail me at me@example.com.")

    assert masked == "Mail me at [EMAIL_1]."
    assert counts["email"] == 1


def test_upi_at_the_end_of_a_sentence_is_masked():
    masked, counts = mask_pii("Send it to sham@okhdfcbank.")

    assert "[UPI_1]" in masked
    assert "sham@okhdfcbank" not in masked
    assert counts["upi"] == 1


def test_amount_after_a_money_word_is_not_masked():
    """"Budget is 9000000000" is money, not a phone number."""

    masked, counts = mask_pii("Budget is 9000000000 for the build.")

    assert "9000000000" in masked
    assert counts["phone"] == 0


def test_non_text_input_is_safe():
    masked, counts = mask_pii(None)

    assert masked == ""
    assert counts["total"] == 0
