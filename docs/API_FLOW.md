# Observed API flow

Evidence: observations from one authorized account on 8 October 2026. No credentials or raw captures are distributed. Public setup changes are tested offline only.

## Preparation

1. Read all required cart and address data.
2. Associate the food address using `shippingAddressId` and `invoiceAddressId`. The food route does not use `deliveryAddressId`.
3. Read the saved card through `meal-mmcheckout-sfxfoodcards-santral/food-card/EDENRED` on `api.tgoapis.com`.
4. POST `https://payment.tgoapps.com/v3/payment/options` with `paymentType=payWithMealCard`. Data fields: `method=EDENRED`, `binCode`, `cardHashId`, numeric `savedCardId`, `savedCard=true`. Values come from the current authorized account.
5. Verify `paymentReady`, the current total, delivery charge and restaurant support.
6. For an authorized purchase, POST `https://payment.tgoapps.com/v2/payment/pay`. The observed saved-card body contains `paymentOptions=[{name:payWithMealCard,cardNo:"",method:EDENRED}]` and root `callbackUrl=https://tysuccess.com`.

The native food channel observed `x-channelid=4`, `x-application-id=5`, `x-storefront-id=1`, supported-payment headers and account/device context. These three constants alone do not constitute a working authenticated session. Native food context and ordinary account token renewal are distinct; native renewal remains unverified.

Do not insert a normal cart read between payment selection and initiation. The earlier sequence lost its selected payment context; placing preparation immediately before initiation produced the SMS form.

## OTP and completion

`payment.py` parses and validates the following forms without executing JavaScript:

| Step | Destination | Fields |
| --- | --- | --- |
| OTP | `api.tgoapis.com/checkout-paymentintegration-integrationgateway-service/callbacks/mealcard/EDENRED/payments/...` | `otpCode` |
| Automatic callback | `api.tgoapis.com/checkout-paymentcore-trendpay-service/callbacks/TGO_.../...` | `otpCode` |
| Completion | `payment.trendyol.com/v2/payment/.../complete` | `mdStatus`, `success`, `paymentId` |

The first HTML exposes the form action directly. The following HTML responses assign `actionUrl` through JavaScript and submit hidden fields. The client extracts these narrowly recognized destinations and fields; it does not run page scripts or follow arbitrary redirects.

Completion returns a Location under `https://tysuccess.com/`. Its fragment contains `payment-result`, which can be Base64 JSON. The decoded result is authoritative for gateway errors. An intermediate `success=true`, HTTP 200 or the success hostname does not establish a completed payment.

The observed SMS screen counts down 90 seconds. Obtain a fresh code promptly and complete the three forms in one invocation. The recorded live callbacks returned an explicit expired-code error. Successful OTP acceptance and a matching created order have not yet been observed.

`edenred-otp` reads from stdin. Do not put a code in a command argument, environment file or fixture from a real account. It is held in memory and removed from saved response echoes. Runtime responses are DPAPI encrypted. Endpoint names in this document are contracts; dynamic callback paths must never be copied into public issues.

## Reconciliation

- Mark the operation pending before transmitting a mutation.
- Do not replay an uncertain payment or OTP request.
- Decode the final result and compare new orders with the saved baseline, total, merchant and product.
- `orders` provides read-only summaries. A generic successful-order reconciliation command is still a contribution target; the original one-off verifier is not distributed.
- `edenred-reconcile-failure` requires a definitive failed gateway result, no new order and an unchanged owned cart before restoring preparation state.
- Restaurant closure, invalid selection and expired authentication are separate failures. If the cart cannot be read, preserve it and investigate.

Historical failures observed: `INVALID_PAYMENT_OPTION_NAME` with an incorrect context; `BASKET_MODIFIED / cart document not found`; `PAYMENT_OPTION_NOT_SELECTED`; `PAY_ERROR` for expired OTP; unavailable delivery after restaurant closure.
