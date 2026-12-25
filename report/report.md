# Zippto Night Owl: do night orders make or lose money?

**Bharat Kaushik** | India AI Open, Round 2, Data Analyst (Gen AI) | December 2026

**They lose money.** After all costs, Zippto lost ₹21.52 on each night order in the first 8 weeks, or ₹6.32 lakh in total. A day order made ₹97.17.

- **Why:** a night order earns ₹48.71 before store costs, but most stores get too few orders to cover the ₹2,300 it costs to open for a night.
- **Free delivery made it worse:** it brought 14.85% more night orders but earned ₹12.48 less per customer.
- **What to do:** stop free night delivery, keep Bengaluru, run Mumbai as a trial, and pause Gurugram and Hyderabad.

**Live dashboard:** [https://zippto-night-owl-oqdyjnxmx3cpgol89fzszd.streamlit.app/](https://zippto-night-owl-oqdyjnxmx3cpgol89fzszd.streamlit.app/)

**Code and data:** [{{repo}}]({{repo}})

**Terms used.** *Night* is midnight to 4 AM IST. *Since launch* is 28 September to 22 November 2026 (weeks 9 to 16, 56 nights). Margins use delivered orders only.

## M1: Data quality

The raw file has 340,249 rows. After cleaning there are 325,642 orders, of which **316,981 were delivered**, plus a separate table of 10,005 refunds.

{{quality_log}}

The remaining checks found no problems: every refund links to an order, every rider and store is in the same city as its order, and every customer exists.

**The decision that mattered most: time zones.** One system, `legacy_pos`, recorded time in UTC, which is 5 hours 30 minutes behind India. An order marked 20:00 UTC was really placed at 1:30 AM IST. Without the fix:

- 8,769 of the 29,343 night orders (30%) would have been counted as day orders.
- 3,302 day orders would have been counted as night orders.

**The order of the steps matters too.** City names were fixed before removing duplicates, because "Mumbai" and "mumbai" made two copies of the same order look different.

## M2: Unit economics

**Margin per order = 22% of (GMV - discount) + delivery fee - rider cost - ₹7 packaging - night store cost**

The night store cost is ₹2,300 for each of the 16 night stores, every night. It is spread over the orders that store received that night.

| Average per order (₹) | Day | Night |
|---|---:|---:|
| Order value (GMV) | 575.30 | 475.08 |
| 22% of (GMV - discount) | 123.99 | 102.13 |
| Delivery fee | 15.00 | 11.58 |
| Rider cost | -34.81 | -58.00 |
| Packaging | -7.00 | -7.00 |
| **Margin before store cost** | **97.17** | **48.71** |
| Night store cost | none | -70.23 |
| **Margin per order** | **97.17** | **-21.52** |

*Lines are rounded, so they may differ from the totals by ₹0.01. The cost sheet gives no store cost for the day.*

A store needs about 47 orders a night to cover its cost. The average is 32.7. Every city loses money, but the gap is much larger in two of them:

| City | Orders per store per night | Margin per night order | Total over 8 weeks |
|---|---:|---:|---:|
| Bengaluru | 45.0 | -₹1.77 | -₹0.18 lakh |
| Mumbai | 40.1 | -₹9.41 | -₹0.84 lakh |
| Gurugram | 23.4 | -₹50.65 | -₹2.65 lakh |
| Hyderabad | 22.6 | -₹52.14 | -₹2.64 lakh |

![Margin per night order by store](../outputs/store_margin.png)

The loss is about the same in all four night hours, between ₹21.24 and ₹21.84 per order. The full table by city and hour is in `outputs/unit_economics_city_hourband.csv`.

## M3: Answers to the 12 questions

{{answers}}

- **Q5:** the promise is 15 minutes at night and 10 minutes by day, so a higher on-time rate does not mean night delivery is faster.
- **Q10:** test rows were removed first and are not counted. Counting them would give 3,702.

The code behind each answer is in the appendix.

## M4: Did free night delivery work?

**No.** Zippto split 42,000 customers at random. 21,098 got free night delivery, and 20,902 (the control group) paid the usual ₹25.

| Per customer, unless stated | Free delivery | Control | Difference (95% range) | Clear effect? |
|---|---:|---:|---:|---|
| Ordered at night | 21.53% | 21.18% | +0.35 points (-0.42 to +1.12) | No |
| Night orders | 0.747 | 0.650 | +14.85% (+10.23% to +19.71%) | Yes |
| Average night order value | ₹475.54 | ₹474.54 | +₹0.99 (-₹4.07 to +₹6.07) | No |
| Margin before store cost | ₹27.82 | ₹40.30 | -₹12.48 (-₹14.15 to -₹10.85) | Yes |

We found no clear rise in the number of night customers. The extra orders came mostly from customers ordering more often. Free delivery needed about 66% more orders to make up for the lost fee, and it got 14.85%.

Margin here is **before** store cost, because a store costs the same to open whichever group orders.

**The effect also wore off.** The lift was 37% in the first week and about zero in the last.

![Weekly lift in night orders](../outputs/weekly_lift.png)

### Could the experiment be wrong?

- **Was the split fair?** Yes. It was 50.2% to 49.8%, which is normal for a random split (p = 0.34).
- **Were the groups alike before launch?** Yes, on past orders, order value and city. The free group had joined about 3 days later on average. Adjusting for that left the result at -₹12.48.
- **Did free delivery just move day orders to night?** We found no sign of it. Day orders per customer showed no clear difference.
- **What we can't know:** the data ends at week 16, so we cannot say what happens to the lift after that.

## M5: Dashboard and extra analysis

The dashboard has five pages: overview, experiment, forecast, what-if and a chat that answers questions about the data. Link: [https://zippto-night-owl-oqdyjnxmx3cpgol89fzszd.streamlit.app/](https://zippto-night-owl-oqdyjnxmx3cpgol89fzszd.streamlit.app/)

- **Forecast:** about 3,538 night orders a week for the next 4 weeks, or 14,152 in total (range 13,607 to 14,697), if nothing changes. Four methods were tested, and repeating the last week had the lowest average error (1.27%).
- **Day orders:** night customers do not order more by day. Both groups placed 3.44 day orders each since launch.

### Ask the data

A user types a question in plain language. Gemini turns it into one SQL query, and the app runs that query on the cleaned data and shows it, so anyone can check it.

- **Safety:** the chat only runs a single read-only query. In a test, all 12 unsafe or broken queries were blocked.
- **Accuracy:** it got 11 of 12 business questions right on the first full run, using `gemini-3.5-flash-lite`. It missed Q8 (night repeat rate) because it counted day orders too. The wording of that question was also partly unclear.

<div class="page"></div>

## M6: Memo to the CFO

{{memo}}

<div class="page"></div>

## M7: AI judgment

{{m7}}

The full record is in [AI_LOG.md]({{repo}}/blob/main/AI_LOG.md).

## Appendix: the code behind each answer

This code comes straight from notebook 03. `orders` holds the cleaned orders. `d` holds delivered orders since launch, with the margin already worked out by [src/margin.py]({{repo}}/blob/main/src/margin.py).

{{queries}}
