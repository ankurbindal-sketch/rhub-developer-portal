---
title: "Customer-Inquiry API"
sidebar_label: "Customer-Inquiry API"
description: "RHUB Customer-Inquiry API (source page not linked in the live documentation sidebar)."
unlisted: true
api_kind: "reference"
api_method: "GET"
api_path: "/ewallet/api/v1/customer-registration/{parameter}?{sortBy}&{sort}&{offset}&{limit}"
api_env_sandbox: "https://sandbox-client.remittanceshub.com:8130/ewallet/api/v1/customer-registration/{parameter}?{sortBy}&{sort}&{offset}&{limit}"
api_env_production: "https://prod-api.remittanceshub.com:9091/ewallet/api/v1/customer-registration/{parameter}?{sortBy}&{sort}&{offset}&{limit}"
---

# Customer-Inquiry API

<span className="rhub-method rhub-method--get">GET</span>

:::warning[Publication status — REVIEW REQUIRED]

This page is reproduced from the source file `customerInquiry.md`, which **is present in the RHUB
documentation source but is commented out of the live documentation sidebar**. The
source therefore does not establish whether this contract is current, superseded or
withdrawn. Treat it as reference material and confirm with RHUB before integrating.

:::

<div className="rhub-endpoint">
  <div className="rhub-endpoint__row">
    <span className="rhub-method rhub-method--get">GET</span>
    <code className="rhub-endpoint__url">{'/ewallet/api/v1/customer-registration/{parameter}?{sortBy}&{sort}&{offset}&{limit}'}</code>
  </div>
  <div className="rhub-endpoint__envs">
    <span className="rhub-endpoint__env"><span className="rhub-endpoint__envname">Sandbox</span><code>https://sandbox-client.remittanceshub.com:8130/ewallet/api/v1/customer-registration/{parameter}?{sortBy}&{sort}&{offset}&{limit}</code></span>
    <span className="rhub-endpoint__env"><span className="rhub-endpoint__envname">Production</span><code>https://prod-api.remittanceshub.com:9091/ewallet/api/v1/customer-registration/{parameter}?{sortBy}&{sort}&{offset}&{limit}</code></span>
  </div>
</div>

The Customer-Inquiry API is used to fetch the details of the customer.

## Request Parameter of all the Customers of the Send Client

| Parameters     | Data Type  | Requirement | Description |
|----------|:-----------:|:-----:|--------|
| all | String | O | To fetch the details of all the customers of the send client. |
| sortBy | String | M | To sort the data based on the creation date of the customer. |
| sort | String | M |  |
| offset | String | M | From where to fetch the data. |
| limit | String | M | The count of the record to be displayed in a single page. |

*Requirement legend: M = Mandatory · O = Optional · C = Conditional*

## Request Details of all the Customers of the Send Client

```http
GET /services HTTP/1.0
HOST: sandbox-client.remittanceshub.com:8130
Content-Type: application/json; charset=utf-8
GET https://sandbox-client.remittanceshub.com:8130/ewallet/api/v1/customer-registration/all?sortBy=creationDate&sort=desc&offset=0&limit=5
```

## Request of the Specific Customer of the Send Client
The details of the specific customer of the send client can be fetched based on the following parameters.
* code
* walletOwnerCode
* customerTypeCode :by default
* customerSubTypeCode
* customerId
* fullName
* mobileNumber
* dateOfBirth
* email
* tradeName

## Related APIs

- [Unlinked source pages overview](/docs/legacy)
- [Source coverage notes](/docs/appendix/source-notes)
