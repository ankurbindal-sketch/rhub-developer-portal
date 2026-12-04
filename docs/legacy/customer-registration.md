---
title: "Customer-Registration API"
sidebar_label: "Customer-Registration API"
description: "RHUB Customer-Registration API (source page not linked in the live documentation sidebar)."
unlisted: true
api_kind: "reference"
api_method: "POST"
api_path: "/api/v1/customer-registration"
api_env_sandbox: "https://sandbox-client.remittanceshub.com:8130/api/v1/customer-registration"
api_env_production: "https://prod-api.remittanceshub.com:9091/api/v1/customer-registration"
---

# Customer-Registration API

<span className="rhub-method rhub-method--post">POST</span>

:::warning[Publication status — REVIEW REQUIRED]

This page is reproduced from the source file `customerRegistration.md`, which **is present in the RHUB
documentation source but is commented out of the live documentation sidebar**. The
source therefore does not establish whether this contract is current, superseded or
withdrawn. Treat it as reference material and confirm with RHUB before integrating.

:::

<div className="rhub-endpoint">
  <div className="rhub-endpoint__row">
    <span className="rhub-method rhub-method--post">POST</span>
    <code className="rhub-endpoint__url">{'/api/v1/customer-registration'}</code>
  </div>
  <div className="rhub-endpoint__envs">
    <span className="rhub-endpoint__env"><span className="rhub-endpoint__envname">Sandbox</span><code>https://sandbox-client.remittanceshub.com:8130/api/v1/customer-registration</code></span>
    <span className="rhub-endpoint__env"><span className="rhub-endpoint__envname">Production</span><code>https://prod-api.remittanceshub.com:9091/api/v1/customer-registration</code></span>
  </div>
</div>

The Customer-Registration API is used to register or create the customer in the system.

## Request Parameter

| Parameters     | Data Type| Requirement | Description |
|----------|:-----:|:-----:|--------|
| customerTypeCode | String | M |  |
| walletOwnerCode | String | M | Send Client Code |
| firstName | String | M |  |
| middleName | String | M |  |
| lastName | String | M |  |
| email | String | M |  |
| mobileNo | String | M |  |
| gender | String | C | Required for individual only |
| nationality | String | C | As aforesaid |
| dateOfBirth | String | C | As aforesaid |
| tradeName | String | C | Required for business only |
| legalStatusCode | String | C | As aforesaid |
| natureOfBusinessCode | String | C | As aforesaid |
| businessRelationshipCode | String | M |  |
| occupationCode | String | C | Required for individual only |
| jobTitle | String | C | As aforesaid |
| jobIndustry | String | C | As aforesaid |
| employerName | String | C | As aforesaid |
| addressline1 | String | M |  |
| addressline2 | String | M |  |
| city | String | M |  |
| state | String | M |  |
| pincode | String | M |  |
| country | String | M |  |
| residenceStatusCode | String | M |  |
| idTypeCode | String | M |  |
| idNumber | String | M |  |
| idIssuedBy | String | M |  |
| idCountry | String | M |  |
| issueDate | String | M |  |
| idExpiry | String | M |  |
| transactionVolumeCode | String | M |  |
| thirdPartyDetermination | String | M |  |
| declaration | String | M |  |
| **Owner Details** |  |  |  |
| firstName | String | C | Required for business only |
| middleName | String | C | As aforesaid |
| lastName | String | C | As aforesaid |
| companyName | String | C | As aforesaid |
| gender | String | C | As aforesaid |
| nationality | String | C | As aforesaid |
| dateOfBirth | String | C | As aforesaid |
| email | String | C | As aforesaid |
| mobileNo | String | C | As aforesaid |
| addressline1 | String | C | As aforesaid |
| addressline2 | String | C | As aforesaid |
| city | String | C | As aforesaid |
| state | String | C | As aforesaid |
| pincode | String | C | As aforesaid |
| country | String | C | As aforesaid |
| residenceStatusCode | String | C | As aforesaid |
| ownerPercentage | String | M |  |
| transactionVolumeCode | String | M |  |

*Requirement legend: M = Mandatory · O = Optional · C = Conditional*

## Request Details

```http
     POST /services HTTP/1.0
     HOST: sandbox-client.remittanceshub.com:8130
     Content-Type: application/json; charset=utf-8
     POST https://sandbox-client.remittanceshub.com:8130/api/v1/customer-registration
     {
    "customerTypeCode": "100001",
    "walletOwnerCode": "1000000291",
    "firstName": "Adarsh",
    "middleName": "Kumar",
       "lastName": "Srivastava",
       "tradeName": "",
       "legalStatusCode": "100001",
       "natureOfBusinessCode": "100001",
       "businessRelationshipCode": "100001",
       "gender": "Male",
       "nationality": "India",
       "dateOfBirth": "31-12-1989",
       "email": "abc.xyz2009@gmail.com",
       "mobileNo": "9999999999",
       "occupationCode": "100001",
       "jobTitle": "Manager",
       "jobIndustry": "IT",
       "employerName": "Estel Telecom",
       "addressLine1": "Paryavaran Complex",
       "addressLine2": "Saket",
       "city": "New Delhi",
       "state": "Delhi",
       "pincode": "110030",
       "country": "IND",
       "residenceStatusCode": "100001",
       "idTypeCode": "100001",
       "idNumber": "ABS124483",
       "idIssuedBy": "Aadhaar India",
       "idCountry": "India",
       "issueDate": "10-10-2009",
       "idExpiry": "10-10-2079",
       "transactionVolumeCode": "100001",
       "thirdPartyDetermination": true,
       "isSenderPep": true,
      "declaration": true,
      "ownerDetails": [
   {
"firstName": "Test",
"middleName": "yes",
"lastName": "test",
"companyName": "Estel Telecom",
"gender": "Male",
"nationality": "India",
"dateOfBirth": "31-01-1998",
"email": "test@gmail.com",
"mobileNo": "456784567",
"addressLine1": "test 1",
"addressLine2": "test 2",
"city": "New Delhi",
"state": "Delhi",
"pincode": "110030",
"country": "IND",
"residenceStatusCode": "100001",
"ownerPercentage": "10",
"transactionVolumeCode": "100001"
   }
         ]
         }
```

## Related APIs

- [Unlinked source pages overview](/docs/legacy)
- [Source coverage notes](/docs/appendix/source-notes)
