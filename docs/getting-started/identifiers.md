---
title: "Identifiers"
sidebar_label: "Identifiers"
description: "What each RHUB identifier is, which call returns it, and where the same value travels under another name."
api_kind: "guide"
---

# Identifiers

RHUB passes several ten-digit codes between APIs, and more than one field is called
`code`. This page says what each identifier is, which call returns it, and where the same
value travels under a different name.

## The identifiers

| Identifier | What the source calls it | Format | Where it comes from |
|---|---|---|---|
| `customerCode` | "The respective code recieved after successful Customer registration" | Numeric, 10 | The top-level `code` in the [Customer registration](/docs/customers/customer-registration) response |
| `customerId` | "The customer id received after successful registration" | String, 16 | The same registration response, alongside `code` |
| `walletOwnerCode` | "Send Client Code for which the customer is being registered" | Numeric, 10 | Assigned to you by RHUB at onboarding |
| `senderCode` | "The send partner code" | Numeric, 10 | Assigned to you by RHUB at onboarding |
| `sendClientCode` | *(see the note below — the source description is wrong)* | Numeric, 10 | Assigned to you by RHUB at onboarding |
| `recieverCode` | "The 10-digit code of the payout partner, as provided in the `receiverCode` field of the Quotation API response" | Numeric, 10 | The `receiverCode` field of the [Quotation](/docs/quotation/quotation) response |
| `forexQuoteId` | "generated when a quotation is created and it is returned on the quotation response" | Numeric, 6–10 | The [Quotation](/docs/quotation/quotation) response |
| `docReferenceNumber` | "Should contains 10 to 30 digits alpha numeric only" | Alphanumeric, 1–30 | The [Document upload](/docs/documents/document-upload) response |
| `sendClientTrxReference` | "The RHUB transaction reference must contain 10 to 30 alphanumeric characters" | Alphanumeric, 10–30 | You generate it; it must be unique |

## Three different fields are called `code`

This is the one that costs integration time. A response field named `code` means something
different depending on which call returned it:

| Returned by | Example | What it is |
|---|---|---|
| [Customer registration](/docs/customers/customer-registration) | `1000000645` | **The `customerCode`.** Ten digits. This is the value other APIs want |
| [VA request status](/docs/virtual-accounts/va-request-status) | `100159` | A virtual account request record code. **Six digits. Not a `customerCode`** |
| [VA currencies](/docs/virtual-accounts/va-currencies) | — | An internal currency code |

A six-digit value in `customerCode` is the VA record code, not the customer's. The length
is the quickest way to tell them apart: `customerCode` is always ten digits.

`customerId` is what links the two. It appears in both the registration response and the
VA request status response, in the same form — sixteen characters ending `B` for a business
or `I` for an individual.

## The same value under different names

Your own ten-digit send client code is named differently by different APIs:

| API | Field name |
|---|---|
| [Quotation](/docs/quotation/quotation) | `senderCode` |
| [Payout](/docs/payout/payout) | `sendClientCode` |
| [Balance enquiry](/docs/balance/balance-enquiry), Virtual Accounts | `walletOwnerCode` |

The payout partner's code is spelled two ways: the [Quotation](/docs/quotation/quotation)
response returns it as `receiverCode`, and the [Payout](/docs/payout/payout) and
[Bank list](/docs/master-apis/bank-list) requests take it as `recieverCode`. The second
spelling is the contract and is reproduced unchanged.

:::note[Two source defects reproduced here as written]

`sendClientCode` is described in the Payout contract as "The send client's transaction
reference number", with the example `1000009999`. The description belongs to a different
field; the example is a ten-digit code. The field is documented as written and the
description is not corrected here.

`recieverCode` is a misspelling in the contract. It is the field name the API expects.

:::

## Finding a code you no longer hold

No published endpoint searches for a customer, so a `customerCode` you have not stored
cannot currently be recovered from the API. Ask RHUB support.

:::note[A customer search API exists in the source but is not published]

The RHUB source documents `GET /ewallet/api/v1/customer-registration/all`, described as
"The customer search api is used to search for the registered customer based on the
customer id or name". It takes `customerId` or `fullName` — either one satisfies the
requirement — scoped by `walletOwnerCode` and `customerTypeCode`, and its response
carries `code`.

That contract is **commented out in the source**, so whether the endpoint is available is
not established here. It is recorded as REVIEW REQUIRED rather than published, and this
page does not treat it as callable. If it is live, it answers the recovery question
above.

:::
