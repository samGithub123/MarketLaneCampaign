# Simulation policy `sim-policy-1.0`

Config hash: `0c09b26e7a87f1ed25bcbfac92b5c3d1a0f477e0cf89805e91307a6f89cf229e`

Rules the response simulator follows. 'measured' numbers come from the 3,600 historical attempts. 'assumed' numbers are our own guesses: the history was not randomized, so it cannot say how much a message changes behaviour.

## Measured from history (checked against the database)

| Setting | Policy | Database now |
|---|---|---|
| bounce_rate | 0.0542 | 0.0542 |
| open_rate_of_delivered | 0.3515 | 0.3515 |
| click_rate_of_opened | 0.2197 | 0.2197 |
| unsubscribe_rate_of_delivered | 0.0079 | 0.0079 |
| refund_rate_of_purchases | 0.1146 | 0.1146 |
| typical_basket_inr | 1310.0 | 1309.95 |

## Organic purchases (no message)

Assumed form. Chance of buying in the 7-day window with no message: built from the customer's own order rate before the cutoff. Customers who never ordered get a small floor, raised a little by recent cart adds.

| Setting | Value |
|---|---|
| weight_last_90_days | 0.5 |
| floor_probability | 0.004 |
| cart_add_bonus_per_add | 0.002 |
| max_probability | 0.6 |
| basket_spread | 0.35 |

## Message effects (assumed)

Assumed. Each factor multiplies the chance of opening, clicking and buying because of the message. None of them depends on the arm label (A or B) or on the cluster number.

| Setting | Value |
|---|---|
| extra_purchase_probability | 0.012 |
| category_match | 1.35 |
| category_mismatch | 0.8 |
| language_mismatch | 0.6 |
| preferred_channel_match | 1.15 |
| discount_for_value_shopper | 1.5 |
| discount_for_balanced_shopper | 1.2 |
| discount_for_premium_shopper | 0.95 |
| information_for_premium_shopper | 1.15 |
| hour_match | 1.1 |
| fatigue_per_recent_contact | 0.75 |
| fatigue_unsubscribe_multiplier | 1.6 |
| open_support_ticket | 0.7 |
| click_bonus_for_purchase | 2.0 |

## Timing

Days after the send. The purchase window and maturity match the frozen experiment plan.

| Setting | Value |
|---|---|
| purchase_window_days | 7 |
| maturity_days | 14 |
| open_delay_hours_max | 48 |
| refund_delay_days_min | 2 |
| refund_delay_days_max | 7 |

## Sensitivity variants

Alternative settings used to check how much the conclusions depend on the assumptions.

- `uplift_half`: {'message.extra_purchase_probability': 0.006}
- `uplift_double`: {'message.extra_purchase_probability': 0.024}
- `strong_fatigue`: {'message.fatigue_per_recent_contact': 0.5}

## Model, in words

1. Every customer, in every arm, can buy without any message (the organic chance), inside the 7-day window.
2. Only A and B customers are sent a message. It bounces at the measured rate; otherwise it may be opened, clicked or unsubscribed from.
3. An opened message adds a small extra chance of a purchase, scaled by how well it fits the customer and reduced by recent contact and open support tickets.
4. A purchase may later be refunded. Contribution counts list value, discount, refund, product cost, recovered cost, fulfilment, return handling and contact cost.

## Limitations

- Message effects are assumptions, not measurements: the historical campaigns were observational.
- Bounce, open, click and unsubscribe rates are from email; push is assumed to behave the same.
- Customers do not influence each other and there are no seasonal effects.
- Refunds are all-or-nothing for the order.
- Simulated results show how the decision process behaves; they say nothing about real customers.
