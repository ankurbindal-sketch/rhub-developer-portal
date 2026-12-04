---
title: "Relationship"
sidebar_label: "Relationship"
description: "RHUB Relationship master API."
api_kind: "reference"
api_method: "GET"
api_path: "/ewallet/api/v1/getRelationship/RHUB/{transactionType}"
api_env_sandbox: "https://sandbox-client.remittanceshub.com:8130/ewallet/api/v1/getRelationship/RHUB/{transactionType}"
api_env_production: "https://prod-api.remittanceshub.com:9091/ewallet/api/v1/getRelationship/RHUB/{transactionType}"
---

# Relationship

<span className="rhub-method rhub-method--get">GET</span>

[Payout API](/docs/payout/payout#transactioninfo-req-param)
[WPT Payout API](/docs/payout/wpt-payout#transactioninfo-req-param)

<div className="rhub-endpoint">
  <div className="rhub-endpoint__row">
    <span className="rhub-method rhub-method--get">GET</span>
    <code className="rhub-endpoint__url">{'/ewallet/api/v1/getRelationship/RHUB/{transactionType}'}</code>
  </div>
  <div className="rhub-endpoint__envs">
    <span className="rhub-endpoint__env"><span className="rhub-endpoint__envname">Sandbox</span><code>https://sandbox-client.remittanceshub.com:8130/ewallet/api/v1/getRelationship/RHUB/{transactionType}</code></span>
    <span className="rhub-endpoint__env"><span className="rhub-endpoint__envname">Production</span><code>https://prod-api.remittanceshub.com:9091/ewallet/api/v1/getRelationship/RHUB/{transactionType}</code></span>
  </div>
</div>

The Relationship API is used to fetch the relation of the beneficiary with the sender.

## Request Parameter

| Parameters      | Input Type | Length | Requirement | Description |
|-----------------|:-------------:|:-------------:|:------------:|-------------|
| transactionType | Alphanumeric | 03 | M | The harmonized Transaction Type. Fixed default value B2C, B2B, C2C, C2B. |

*Requirement legend: M = Mandatory · O = Optional · C = Conditional*

## Request Details

```http
GET /services HTTP/1.0
HOST: sandbox-client.remittanceshub.com:8130
Content-Type: application/json; charset=utf-8
GET https://sandbox-client.remittanceshub.com:8130/ewallet/api/v1/getRelationship/RHUB/B2B/
```

## Response Parameter

| Parameters        | Data Type | Requirement | Description                                                                 |
|-------------------|:-----------:|:------------:|-------------------------------------------------------------------------------|
| requestTime | String | M | This is the requested date and time in the Day Mmm DD HH:MM:SS TIMEZONE YYYY. |
| responseTime | String | M | This is the response date and time in the Day Mmm DD HH:MM:SS TIMEZONE YYYY. |
| resultCode | String | M | The unique code of the status of the transaction. |
| resultDescription | String | M | Description of the status of the transaction. |
| **Result** |  |  |  |
| Result - data | String | M |  |
| Result - value | String | M |  |

*Requirement legend: M = Mandatory · O = Optional · C = Conditional*

## Response Details

```json
{
"requestTime": "Tue Jan 28 16:10:38 IST 2025",
"responseTime": "Tue Jan 28 16:10:38 IST 2025",
"resultCode": "0",
"resultDescription": "Transaction successful",
"result": [
    {
        "data": "RHR004",
        "value": "Employer"
    },
    {
        "data": "RHR003",
        "value": "Vendor"
    },
    {
        "data": "RHR002",
        "value": "Supplier"
    },
    {
        "data": "RHR001",
        "value": "Employee"
    }
]
}
```

## Related APIs

- [All master APIs](/docs/master-apis)
- [Payout](/docs/payout/payout)
- [Customer Registration](/docs/customers/customer-registration)
