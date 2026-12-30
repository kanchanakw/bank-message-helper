"""Group the 77 BANKING77 labels into the four teams used by this project."""

CARD = {
    "activate_my_card", "apple_pay_or_google_pay", "atm_support", "card_about_to_expire",
    "card_acceptance", "card_arrival", "card_delivery_estimate", "card_linking",
    "card_not_working", "card_payment_fee_charged", "card_payment_not_recognised",
    "card_payment_wrong_exchange_rate", "card_swallowed", "cash_withdrawal_charge",
    "cash_withdrawal_not_recognised", "change_pin", "compromised_card",
    "contactless_not_working", "declined_card_payment", "declined_cash_withdrawal",
    "disposable_card_limits", "extra_charge_on_statement", "get_disposable_virtual_card",
    "get_physical_card", "getting_spare_card", "getting_virtual_card", "lost_or_stolen_card",
    "order_physical_card", "pending_card_payment", "pending_cash_withdrawal", "pin_blocked",
    "Refund_not_showing_up", "request_refund", "reverted_card_payment?",
    "supported_cards_and_currencies", "transaction_charged_twice", "virtual_card_not_working",
    "visa_or_mastercard", "wrong_amount_of_cash_received",
    "wrong_exchange_rate_for_cash_withdrawal",
}
TRANSFER = {
    "balance_not_updated_after_bank_transfer", "beneficiary_not_allowed", "cancel_transfer",
    "declined_transfer", "direct_debit_payment_not_recognised", "failed_transfer",
    "pending_transfer", "receiving_money", "transfer_fee_charged", "transfer_into_account",
    "transfer_not_received_by_recipient", "transfer_timing",
}
TOP_UP = {
    "automatic_top_up", "balance_not_updated_after_cheque_or_cash_deposit", "pending_top_up",
    "top_up_by_bank_transfer_charge", "top_up_by_card_charge", "top_up_by_cash_or_cheque",
    "top_up_failed", "top_up_limits", "top_up_reverted", "topping_up_by_card", "verify_top_up",
}
ACCOUNT = {
    "age_limit", "country_support", "edit_personal_details", "exchange_charge", "exchange_rate",
    "exchange_via_app", "fiat_currency_support", "lost_or_stolen_phone", "passcode_forgotten",
    "terminate_account", "unable_to_verify_identity", "verify_my_identity",
    "verify_source_of_funds", "why_verify_identity",
}

GROUPS = {"card": CARD, "transfer": TRANSFER, "top_up": TOP_UP, "account": ACCOUNT}
TEAM_BY_LABEL = {label: team for team, labels in GROUPS.items() for label in labels}

# A slow answer to these messages can cost the customer money.
URGENT_LABELS = {
    "lost_or_stolen_card", "compromised_card", "card_payment_not_recognised",
    "cash_withdrawal_not_recognised",
}
