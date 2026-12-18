# API costs

Budget for step 3 (concept art): $15.00. Prices per 1M tokens for gpt-image-2: text in $5.00, image in $8.00, image out $30.00 (https://developers.openai.com/api/docs/pricing).
Cost = tokens from the API's `usage` field x those prices.

| # | UTC time | step | model | endpoint | output | status | text in | image in | image out | cost_usd |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 2026-12-09 09:40:08 | 3 concept | gpt-image-2 | images/edits | - | HTTP 500 | 0 | 0 | 0 | $0.0000 |
| 2 | 2026-12-09 09:41:17 | 3 concept | gpt-image-2 | images/edits | concept/side_v1.png | ok | 186 | 1536 | 5488 | $0.1779 |
| 3 | 2026-12-09 09:46:15 | 3 concept | gpt-image-2 | images/edits | concept/side_v2.png | ok | 310 | 1536 | 5488 | $0.1785 |

## Step 9: blind panel review

Budget for step 9: $60.00. Judges run headless (`claude -p --output-format json`); cost = the reply's `total_cost_usd`. Tokens: input incl. cache, output.

| # | UTC time | step | model | endpoint | output | status | input tokens | output tokens | cost_usd |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 2026-12-10 22:21:35 | 9 panel | claude-fable-5-2 | claude -p | - (retried as the next row) | error: flags lost, plain-text reply, cost not reported | ? | ? | unknown |
| 2 | 2026-12-10 22:22:34 | 9 panel | claude-fable-5-2 | claude -p | review/raw/fable_bzvtt6.json | ok | 12576 | 224 | $0.1015 |
| 3 | 2026-12-10 22:23:07 | 9 panel | claude-opus-5-5 | claude -p | review/raw/opus_623ha6.json | ok | 9842 | 210 | $0.0399 |
| 4 | 2026-12-10 22:23:07 | 9 panel | claude-opus-5-5 | claude -p | review/raw/opus_bzvtt6.json | ok | 9856 | 215 | $0.0401 |
| 5 | 2026-12-10 22:23:07 | 9 panel | claude-fable-5-2 | claude -p | review/raw/fable_623ha6.json | ok | 12558 | 202 | $0.0622 |
| 6 | 2026-12-10 22:23:07 | 9 panel | claude-sonnet-5-5 | claude -p | review/raw/sonnet_bzvtt6.json | ok | 9715 | 201 | $0.0196 |
| 7 | 2026-12-10 22:23:10 | 9 panel | claude-sonnet-5-5 | claude -p | review/raw/sonnet_623ha6.json | ok | 9701 | 185 | $0.0156 |
| 8 | 2026-12-10 22:23:10 | 9 panel | claude-fable-5-2 | claude -p | review/raw/fable_akgc6q.json | ok | 12564 | 209 | $0.0625 |
| 9 | 2026-12-10 22:23:11 | 9 panel | claude-sonnet-5-5 | claude -p | review/raw/sonnet_akgc6q.json | ok | 9707 | 201 | $0.0158 |
| 10 | 2026-12-10 22:23:12 | 9 panel | claude-opus-5-5 | claude -p | review/raw/opus_akgc6q.json | ok | 9850 | 297 | $0.0334 |
| 11 | 2026-12-10 22:23:14 | 9 panel | claude-fable-5-2 | claude -p | review/raw/fable_9sz7k9.json | ok | 12574 | 216 | $0.0629 |
| 12 | 2026-12-10 22:23:14 | 9 panel | claude-opus-5-5 | claude -p | review/raw/opus_9sz7k9.json | ok | 9860 | 218 | $0.0319 |
| 13 | 2026-12-10 22:23:15 | 9 panel | claude-sonnet-5-5 | claude -p | review/raw/sonnet_9sz7k9.json | ok | 9717 | 201 | $0.0158 |
| 14 | 2026-12-10 22:23:16 | 9 panel | claude-fable-5-2 | claude -p | review/raw/fable_faw7sy.json | ok | 12564 | 216 | $0.0628 |
| 15 | 2026-12-10 22:23:18 | 9 panel | claude-sonnet-5-5 | claude -p | review/raw/sonnet_faw7sy.json | ok | 9707 | 194 | $0.0157 |
| 16 | 2026-12-10 22:23:19 | 9 panel | claude-fable-5-2 | claude -p | review/raw/fable_jn2bhg.json | ok | 12572 | 205 | $0.0624 |
| 17 | 2026-12-10 22:23:19 | 9 panel | claude-opus-5-5 | claude -p | review/raw/opus_faw7sy.json | ok | 9850 | 303 | $0.0335 |
| 18 | 2026-12-10 22:23:20 | 9 panel | claude-opus-5-5 | claude -p | review/raw/opus_jn2bhg.json | ok | 9858 | 209 | $0.0317 |
| 19 | 2026-12-10 22:23:22 | 9 panel | claude-sonnet-5-5 | claude -p | review/raw/sonnet_jn2bhg.json | ok | 9712 | 193 | $0.0157 |
| 20 | 2026-12-10 22:23:23 | 9 panel | claude-fable-5-2 | claude -p | review/raw/fable_buxwjd.json | ok | 12564 | 215 | $0.0628 |
| 21 | 2026-12-10 22:23:24 | 9 panel | claude-sonnet-5-5 | claude -p | review/raw/sonnet_buxwjd.json | ok | 9707 | 209 | $0.0158 |
| 22 | 2026-12-10 22:23:24 | 9 panel | claude-opus-5-5 | claude -p | review/raw/opus_buxwjd.json | ok | 9850 | 291 | $0.0333 |
| 23 | 2026-12-10 22:23:26 | 9 panel | claude-fable-5-2 | claude -p | review/raw/fable_xxeb47.json | ok | 12564 | 193 | $0.0619 |
| 24 | 2026-12-10 22:23:27 | 9 panel | claude-opus-5-5 | claude -p | review/raw/opus_xxeb47.json | ok | 9850 | 205 | $0.0316 |
| 25 | 2026-12-10 22:23:28 | 9 panel | claude-sonnet-5-5 | claude -p | review/raw/sonnet_xxeb47.json | ok | 9707 | 196 | $0.0157 |
| 26 | 2026-12-10 22:23:28 | 9 panel | claude-fable-5-2 | claude -p | review/raw/fable_xxzscz.json | ok | 12564 | 214 | $0.0627 |
| 27 | 2026-12-10 22:23:30 | 9 panel | claude-opus-5-5 | claude -p | review/raw/opus_xxzscz.json | ok | 9850 | 197 | $0.0314 |
| 28 | 2026-12-10 22:23:31 | 9 panel | claude-sonnet-5-5 | claude -p | review/raw/sonnet_xxzscz.json | ok | 9707 | 201 | $0.0158 |
| 29 | 2026-12-10 22:23:32 | 9 panel | claude-fable-5-2 | claude -p | review/raw/fable_ygpqrc.json | ok | 12572 | 226 | $0.0633 |
| 30 | 2026-12-10 22:23:33 | 9 panel | claude-opus-5-5 | claude -p | review/raw/opus_ygpqrc.json | ok | 9858 | 332 | $0.0342 |
| 31 | 2026-12-10 22:23:33 | 9 panel | claude-sonnet-5-5 | claude -p | review/raw/sonnet_ygpqrc.json | ok | 9712 | 194 | $0.0157 |
| 32 | 2026-12-10 22:23:35 | 9 panel | claude-fable-5-2 | claude -p | review/raw/fable_dw4dc8.json | ok | 12572 | 218 | $0.0630 |
| 33 | 2026-12-10 22:23:37 | 9 panel | claude-opus-5-5 | claude -p | review/raw/opus_dw4dc8.json | ok | 9858 | 364 | $0.0348 |
| 34 | 2026-12-10 22:23:38 | 9 panel | claude-sonnet-5-5 | claude -p | review/raw/sonnet_dw4dc8.json | ok | 9712 | 198 | $0.0157 |
| 35 | 2026-12-10 22:23:38 | 9 panel | claude-fable-5-2 | claude -p | review/raw/fable_s9kxv7.json | ok | 12572 | 223 | $0.0632 |
| 36 | 2026-12-10 22:23:41 | 9 panel | claude-sonnet-5-5 | claude -p | review/raw/sonnet_s9kxv7.json | ok | 9712 | 209 | $0.0159 |
| 37 | 2026-12-10 22:23:42 | 9 panel | claude-opus-5-5 | claude -p | review/raw/opus_s9kxv7.json | ok | 9858 | 401 | $0.0355 |
| 38 | 2026-12-10 22:23:42 | 9 panel | claude-fable-5-2 | claude -p | review/raw/fable_93pd9g.json | ok | 12566 | 223 | $0.0631 |
| 39 | 2026-12-10 22:23:43 | 9 panel | claude-opus-5-5 | claude -p | review/raw/opus_93pd9g.json | ok | 9852 | 335 | $0.0342 |
| 40 | 2026-12-10 22:23:45 | 9 panel | claude-sonnet-5-5 | claude -p | review/raw/sonnet_93pd9g.json | ok | 9706 | 196 | $0.0157 |
| 41 | 2026-12-10 22:23:46 | 9 panel | claude-opus-5-5 | claude -p | review/raw/opus_n9ut8y.json | ok | 9858 | 220 | $0.0319 |
| 42 | 2026-12-10 22:23:46 | 9 panel | claude-fable-5-2 | claude -p | review/raw/fable_n9ut8y.json | ok | 12572 | 218 | $0.0630 |
| 43 | 2026-12-10 22:23:47 | 9 panel | claude-sonnet-5-5 | claude -p | review/raw/sonnet_n9ut8y.json | ok | 9712 | 197 | $0.0157 |
| 44 | 2026-12-10 22:23:49 | 9 panel | claude-opus-5-5 | claude -p | review/raw/opus_gxt3qd.json | ok | 9858 | 193 | $0.0314 |
| 45 | 2026-12-10 22:23:49 | 9 panel | claude-fable-5-2 | claude -p | review/raw/fable_gxt3qd.json | ok | 12572 | 216 | $0.0629 |
| 46 | 2026-12-10 22:23:50 | 9 panel | claude-sonnet-5-5 | claude -p | review/raw/sonnet_gxt3qd.json | ok | 9712 | 202 | $0.0158 |
| 47 | 2026-12-10 22:23:51 | 9 panel | claude-fable-5-2 | claude -p | review/raw/fable_rm92y7.json | ok | 12564 | 214 | $0.0627 |
| 48 | 2026-12-10 22:23:53 | 9 panel | claude-opus-5-5 | claude -p | review/raw/opus_rm92y7.json | ok | 9850 | 212 | $0.0317 |
| 49 | 2026-12-10 22:23:53 | 9 panel | claude-sonnet-5-5 | claude -p | review/raw/sonnet_rm92y7.json | ok | 9707 | 207 | $0.0158 |
| 50 | 2026-12-10 22:23:54 | 9 panel | claude-fable-5-2 | claude -p | review/raw/fable_fzxb53.json | ok | 12564 | 218 | $0.0629 |
| 51 | 2026-12-10 22:23:57 | 9 panel | claude-opus-5-5 | claude -p | review/raw/opus_fzxb53.json | ok | 9850 | 361 | $0.0347 |
| 52 | 2026-12-10 22:23:57 | 9 panel | claude-sonnet-5-5 | claude -p | review/raw/sonnet_fzxb53.json | ok | 9707 | 194 | $0.0157 |
| 53 | 2026-12-10 22:23:57 | 9 panel | claude-fable-5-2 | claude -p | review/raw/fable_ykgpes.json | ok | 12564 | 211 | $0.0626 |
| 54 | 2026-12-10 22:23:58 | 9 panel | claude-opus-5-5 | claude -p | review/raw/opus_ykgpes.json | ok | 9850 | 238 | $0.0322 |
| 55 | 2026-12-10 22:24:01 | 9 panel | claude-sonnet-5-5 | claude -p | review/raw/sonnet_ykgpes.json | ok | 9707 | 198 | $0.0157 |
| 56 | 2026-12-10 22:24:01 | 9 panel | claude-fable-5-2 | claude -p | review/raw/fable_kbtvwm.json | ok | 12572 | 202 | $0.0623 |
| 57 | 2026-12-10 22:24:02 | 9 panel | claude-opus-5-5 | claude -p | review/raw/opus_kbtvwm.json | ok | 9858 | 203 | $0.0316 |
| 58 | 2026-12-10 22:24:02 | 9 panel | claude-sonnet-5-5 | claude -p | review/raw/sonnet_kbtvwm.json | ok | 9712 | 200 | $0.0158 |
| 59 | 2026-12-10 22:24:05 | 9 panel | claude-fable-5-2 | claude -p | review/raw/fable_gac3cy.json | ok | 12564 | 208 | $0.0625 |
| 60 | 2026-12-10 22:24:05 | 9 panel | claude-opus-5-5 | claude -p | review/raw/opus_gac3cy.json | ok | 9850 | 206 | $0.0316 |
| 61 | 2026-12-10 22:24:06 | 9 panel | claude-sonnet-5-5 | claude -p | review/raw/sonnet_gac3cy.json | ok | 9707 | 199 | $0.0157 |
| 62 | 2026-12-10 22:24:06 | 9 panel | claude-fable-5-2 | claude -p | review/raw/fable_srux56.json | ok | 12548 | 200 | $0.0620 |
| 63 | 2026-12-10 22:24:08 | 9 panel | claude-opus-5-5 | claude -p | review/raw/opus_srux56.json | ok | 9834 | 190 | $0.0312 |
| 64 | 2026-12-10 22:24:09 | 9 panel | claude-sonnet-5-5 | claude -p | review/raw/sonnet_srux56.json | ok | 9692 | 188 | $0.0156 |
| 65 | 2026-12-10 22:24:10 | 9 panel | claude-fable-5-2 | claude -p | review/raw/fable_s5xa22.json | ok | 12564 | 242 | $0.0638 |
| 66 | 2026-12-10 22:24:11 | 9 panel | claude-opus-5-5 | claude -p | review/raw/opus_s5xa22.json | ok | 9850 | 282 | $0.0331 |
| 67 | 2026-12-10 22:24:12 | 9 panel | claude-sonnet-5-5 | claude -p | review/raw/sonnet_s5xa22.json | ok | 9707 | 193 | $0.0157 |
| 68 | 2026-12-10 22:24:14 | 9 panel | claude-fable-5-2 | claude -p | review/raw/fable_rey7ps.json | ok | 12564 | 202 | $0.0622 |
| 69 | 2026-12-10 22:24:14 | 9 panel | claude-opus-5-5 | claude -p | review/raw/opus_rey7ps.json | ok | 9850 | 224 | $0.0320 |
| 70 | 2026-12-10 22:24:15 | 9 panel | claude-sonnet-5-5 | claude -p | review/raw/sonnet_rey7ps.json | ok | 9707 | 207 | $0.0158 |
| 71 | 2026-12-10 22:24:16 | 9 panel | claude-fable-5-2 | claude -p | review/raw/fable_s5g7gp.json | ok | 12572 | 222 | $0.0631 |
| 72 | 2026-12-10 22:24:18 | 9 panel | claude-opus-5-5 | claude -p | review/raw/opus_s5g7gp.json | ok | 9858 | 225 | $0.0320 |
| 73 | 2026-12-10 22:24:18 | 9 panel | claude-sonnet-5-5 | claude -p | review/raw/sonnet_s5g7gp.json | ok | 9712 | 199 | $0.0158 |
| 74 | 2026-12-10 22:24:19 | 9 panel | claude-fable-5-2 | claude -p | review/raw/fable_b5jyeh.json | ok | 12572 | 202 | $0.0623 |
| 75 | 2026-12-10 22:24:20 | 9 panel | claude-opus-5-5 | claude -p | review/raw/opus_b5jyeh.json | ok | 9858 | 210 | $0.0317 |
| 76 | 2026-12-10 22:24:22 | 9 panel | claude-sonnet-5-5 | claude -p | review/raw/sonnet_b5jyeh.json | ok | 9712 | 202 | $0.0158 |
| 77 | 2026-12-10 22:24:22 | 9 panel | claude-fable-5-2 | claude -p | review/raw/fable_hwwayw.json | ok | 12564 | 207 | $0.0624 |
| 78 | 2026-12-10 22:24:23 | 9 panel | claude-opus-5-5 | claude -p | review/raw/opus_hwwayw.json | ok | 9850 | 203 | $0.0315 |
| 79 | 2026-12-10 22:24:24 | 9 panel | claude-sonnet-5-5 | claude -p | review/raw/sonnet_hwwayw.json | ok | 9707 | 188 | $0.0156 |
| 80 | 2026-12-10 22:24:26 | 9 panel | claude-fable-5-2 | claude -p | review/raw/fable_z8ufre.json | ok | 12564 | 193 | $0.0619 |
| 81 | 2026-12-10 22:24:27 | 9 panel | claude-sonnet-5-5 | claude -p | review/raw/sonnet_z8ufre.json | ok | 9707 | 192 | $0.0157 |
| 82 | 2026-12-10 22:24:27 | 9 panel | claude-opus-5-5 | claude -p | review/raw/opus_z8ufre.json | ok | 9850 | 304 | $0.0336 |
| 83 | 2026-12-10 22:24:29 | 9 panel | claude-fable-5-2 | claude -p | review/raw/fable_38dmse.json | ok | 12558 | 219 | $0.0629 |
| 84 | 2026-12-10 22:24:29 | 9 panel | claude-opus-5-5 | claude -p | review/raw/opus_38dmse.json | ok | 9844 | 194 | $0.0313 |
| 85 | 2026-12-10 22:24:31 | 9 panel | claude-sonnet-5-5 | claude -p | review/raw/sonnet_38dmse.json | ok | 9701 | 190 | $0.0156 |
| 86 | 2026-12-10 22:24:32 | 9 panel | claude-fable-5-2 | claude -p | review/raw/fable_49zyxr.json | ok | 12566 | 221 | $0.0630 |
| 87 | 2026-12-10 22:24:33 | 9 panel | claude-opus-5-5 | claude -p | review/raw/opus_49zyxr.json | ok | 9852 | 217 | $0.0318 |
| 88 | 2026-12-10 22:24:33 | 9 panel | claude-sonnet-5-5 | claude -p | review/raw/sonnet_49zyxr.json | ok | 9706 | 187 | $0.0156 |
| 89 | 2026-12-10 22:24:35 | 9 panel | claude-fable-5-2 | claude -p | review/raw/fable_cutume.json | ok | 12548 | 207 | $0.0623 |
| 90 | 2026-12-10 22:24:35 | 9 panel | claude-opus-5-5 | claude -p | review/raw/opus_cutume.json | ok | 9834 | 191 | $0.0312 |
| 91 | 2026-12-10 22:24:36 | 9 panel | claude-sonnet-5-5 | claude -p | review/raw/sonnet_cutume.json | ok | 9692 | 192 | $0.0156 |
| 92 | 2026-12-10 22:24:38 | 9 panel | claude-fable-5-2 | claude -p | review/raw/fable_3nzj3c.json | ok | 12574 | 219 | $0.0630 |
| 93 | 2026-12-10 22:24:39 | 9 panel | claude-sonnet-5-5 | claude -p | review/raw/sonnet_3nzj3c.json | ok | 9717 | 196 | $0.0157 |
| 94 | 2026-12-10 22:24:41 | 9 panel | claude-fable-5-2 | claude -p | review/raw/fable_t4gtqw.json | ok | 12572 | 215 | $0.0628 |
| 95 | 2026-12-10 22:24:41 | 9 panel | claude-opus-5-5 | claude -p | review/raw/opus_3nzj3c.json | ok | 9860 | 431 | $0.0362 |
| 96 | 2026-12-10 22:24:42 | 9 panel | claude-opus-5-5 | claude -p | review/raw/opus_t4gtqw.json | ok | 9858 | 227 | $0.0321 |
| 97 | 2026-12-10 22:24:43 | 9 panel | claude-sonnet-5-5 | claude -p | review/raw/sonnet_t4gtqw.json | ok | 9712 | 196 | $0.0157 |
| 98 | 2026-12-10 22:24:45 | 9 panel | claude-fable-5-2 | claude -p | review/raw/fable_47s9g2.json | ok | 12566 | 216 | $0.0628 |
| 99 | 2026-12-10 22:24:45 | 9 panel | claude-opus-5-5 | claude -p | review/raw/opus_47s9g2.json | ok | 9852 | 223 | $0.0320 |
| 100 | 2026-12-10 22:24:46 | 9 panel | claude-sonnet-5-5 | claude -p | review/raw/sonnet_47s9g2.json | ok | 9706 | 196 | $0.0157 |
| 101 | 2026-12-10 22:24:47 | 9 panel | claude-fable-5-2 | claude -p | review/raw/fable_5vqf7r.json | ok | 12574 | 221 | $0.0631 |
| 102 | 2026-12-10 22:24:49 | 9 panel | claude-opus-5-5 | claude -p | review/raw/opus_5vqf7r.json | ok | 9860 | 212 | $0.0318 |
| 103 | 2026-12-10 22:24:49 | 9 panel | claude-sonnet-5-5 | claude -p | review/raw/sonnet_5vqf7r.json | ok | 9717 | 206 | $0.0158 |
| 104 | 2026-12-10 22:24:50 | 9 panel | claude-fable-5-2 | claude -p | review/raw/fable_nz3d2z.json | ok | 12572 | 220 | $0.0630 |
| 105 | 2026-12-10 22:24:51 | 9 panel | claude-opus-5-5 | claude -p | review/raw/opus_nz3d2z.json | ok | 9858 | 220 | $0.0319 |
| 106 | 2026-12-10 22:24:53 | 9 panel | claude-sonnet-5-5 | claude -p | review/raw/sonnet_nz3d2z.json | ok | 9712 | 187 | $0.0156 |
| 107 | 2026-12-10 22:24:53 | 9 panel | claude-fable-5-2 | claude -p | review/raw/fable_zn7f5r.json | ok | 12572 | 212 | $0.0627 |
| 108 | 2026-12-10 22:24:55 | 9 panel | claude-sonnet-5-5 | claude -p | review/raw/sonnet_zn7f5r.json | ok | 9712 | 201 | $0.0158 |
| 109 | 2026-12-10 22:24:56 | 9 panel | claude-opus-5-5 | claude -p | review/raw/opus_zn7f5r.json | ok | 9858 | 373 | $0.0350 |
| 110 | 2026-12-10 22:24:57 | 9 panel | claude-fable-5-2 | claude -p | review/raw/fable_7d443s.json | ok | 12558 | 204 | $0.0623 |
| 111 | 2026-12-10 22:24:59 | 9 panel | claude-sonnet-5-5 | claude -p | review/raw/sonnet_7d443s.json | ok | 9701 | 192 | $0.0157 |
| 112 | 2026-12-10 22:24:59 | 9 panel | claude-fable-5-2 | claude -p | review/raw/fable_2e23ds.json | ok | 12566 | 202 | $0.0623 |
| 113 | 2026-12-10 22:25:00 | 9 panel | claude-opus-5-5 | claude -p | review/raw/opus_7d443s.json | ok | 9844 | 456 | $0.0366 |
| 114 | 2026-12-10 22:25:03 | 9 panel | claude-sonnet-5-5 | claude -p | review/raw/sonnet_2e23ds.json | ok | 9706 | 202 | $0.0158 |
| 115 | 2026-12-10 22:25:03 | 9 panel | claude-opus-5-5 | claude -p | review/raw/opus_2e23ds.json | ok | 9852 | 475 | $0.0370 |
| 116 | 2026-12-10 22:25:04 | 9 panel | claude-fable-5-2 | claude -p | review/raw/fable_z28786.json | ok | 12548 | 189 | $0.0616 |
| 117 | 2026-12-10 22:25:04 | 9 panel | claude-opus-5-5 | claude -p | review/raw/opus_z28786.json | ok | 9834 | 194 | $0.0313 |
| 118 | 2026-12-10 22:25:07 | 9 panel | claude-sonnet-5-5 | claude -p | review/raw/sonnet_z28786.json | ok | 9692 | 185 | $0.0156 |
| 119 | 2026-12-10 22:25:07 | 9 panel | claude-fable-5-2 | claude -p | review/raw/fable_97hxa4.json | ok | 12566 | 209 | $0.0625 |
| 120 | 2026-12-10 22:25:08 | 9 panel | claude-sonnet-5-5 | claude -p | review/raw/sonnet_97hxa4.json | ok | 9706 | 193 | $0.0157 |
| 121 | 2026-12-10 22:25:09 | 9 panel | claude-opus-5-5 | claude -p | review/raw/opus_97hxa4.json | ok | 9852 | 365 | $0.0348 |

## Step 10: panel rerun after the fixes

Budget for step 10: $60.00. Judges run headless (`claude -p --output-format json`); cost = the reply's `total_cost_usd`. Tokens: input incl. cache, output.

| # | UTC time | step | model | endpoint | output | status | input tokens | output tokens | cost_usd |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 2026-12-10 23:47:39 | 10 rerun | claude-fable-5-2 | claude -p | review/after/raw/fable_tnb2ze.json | ok | 12578 | 237 | $0.1020 |
| 2 | 2026-12-10 23:47:45 | 10 rerun | claude-fable-5-2 | claude -p | review/after/raw/fable_xgwh3m.json | ok | 12578 | 208 | $0.0626 |
| 3 | 2026-12-10 23:47:45 | 10 rerun | claude-sonnet-5-5 | claude -p | review/after/raw/sonnet_tnb2ze.json | ok | 9721 | 203 | $0.0197 |
| 4 | 2026-12-10 23:47:46 | 10 rerun | claude-opus-5-5 | claude -p | review/after/raw/opus_tnb2ze.json | ok | 9862 | 310 | $0.0420 |
| 5 | 2026-12-10 23:47:47 | 10 rerun | claude-opus-5-5 | claude -p | review/after/raw/opus_xgwh3m.json | ok | 9862 | 228 | $0.0404 |
| 6 | 2026-12-10 23:47:49 | 10 rerun | claude-sonnet-5-5 | claude -p | review/after/raw/sonnet_xgwh3m.json | ok | 9722 | 204 | $0.0158 |
| 7 | 2026-12-10 23:47:50 | 10 rerun | claude-fable-5-2 | claude -p | review/after/raw/fable_ggf322.json | ok | 12562 | 217 | $0.0628 |
| 8 | 2026-12-10 23:47:51 | 10 rerun | claude-opus-5-5 | claude -p | review/after/raw/opus_ggf322.json | ok | 9851 | 215 | $0.0318 |
| 9 | 2026-12-10 23:47:51 | 10 rerun | claude-sonnet-5-5 | claude -p | review/after/raw/sonnet_ggf322.json | ok | 9706 | 202 | $0.0158 |
| 10 | 2026-12-10 23:47:53 | 10 rerun | claude-fable-5-2 | claude -p | review/after/raw/fable_a4m4c8.json | ok | 12578 | 226 | $0.0633 |
| 11 | 2026-12-10 23:47:54 | 10 rerun | claude-opus-5-5 | claude -p | review/after/raw/opus_a4m4c8.json | ok | 9864 | 224 | $0.0320 |
| 12 | 2026-12-10 23:47:55 | 10 rerun | claude-sonnet-5-5 | claude -p | review/after/raw/sonnet_a4m4c8.json | ok | 9722 | 208 | $0.0159 |
| 13 | 2026-12-10 23:47:55 | 10 rerun | claude-fable-5-2 | claude -p | review/after/raw/fable_rgrmy8.json | ok | 12578 | 207 | $0.0626 |
| 14 | 2026-12-10 23:47:58 | 10 rerun | claude-sonnet-5-5 | claude -p | review/after/raw/sonnet_rgrmy8.json | ok | 9722 | 194 | $0.0157 |
| 15 | 2026-12-10 23:47:58 | 10 rerun | claude-opus-5-5 | claude -p | review/after/raw/opus_rgrmy8.json | ok | 9864 | 238 | $0.0323 |
| 16 | 2026-12-10 23:47:59 | 10 rerun | claude-fable-5-2 | claude -p | review/after/raw/fable_98dffb.json | ok | 12564 | 234 | $0.0635 |
| 17 | 2026-12-10 23:48:02 | 10 rerun | claude-sonnet-5-5 | claude -p | review/after/raw/sonnet_98dffb.json | ok | 9707 | 202 | $0.0158 |
| 18 | 2026-12-10 23:48:02 | 10 rerun | claude-opus-5-5 | claude -p | review/after/raw/opus_98dffb.json | ok | 9850 | 425 | $0.0360 |
| 19 | 2026-12-10 23:48:02 | 10 rerun | claude-fable-5-2 | claude -p | review/after/raw/fable_t4pj48.json | ok | 12574 | 204 | $0.0625 |
| 20 | 2026-12-10 23:48:05 | 10 rerun | claude-opus-5-5 | claude -p | review/after/raw/opus_t4pj48.json | ok | 9856 | 398 | $0.0355 |
| 21 | 2026-12-10 23:48:06 | 10 rerun | claude-sonnet-5-5 | claude -p | review/after/raw/sonnet_t4pj48.json | ok | 9710 | 213 | $0.0159 |
| 22 | 2026-12-10 23:48:06 | 10 rerun | claude-fable-5-2 | claude -p | review/after/raw/fable_yd2jwf.json | ok | 12578 | 214 | $0.0629 |
| 23 | 2026-12-10 23:48:07 | 10 rerun | claude-opus-5-5 | claude -p | review/after/raw/opus_yd2jwf.json | ok | 9864 | 359 | $0.0347 |
| 24 | 2026-12-10 23:48:09 | 10 rerun | claude-sonnet-5-5 | claude -p | review/after/raw/sonnet_yd2jwf.json | ok | 9722 | 209 | $0.0159 |
| 25 | 2026-12-10 23:48:10 | 10 rerun | claude-opus-5-5 | claude -p | review/after/raw/opus_mx8c9p.json | ok | 9864 | 188 | $0.0313 |
| 26 | 2026-12-10 23:48:10 | 10 rerun | claude-fable-5-2 | claude -p | review/after/raw/fable_mx8c9p.json | ok | 12578 | 222 | $0.0632 |
| 27 | 2026-12-10 23:48:11 | 10 rerun | claude-sonnet-5-5 | claude -p | review/after/raw/sonnet_mx8c9p.json | ok | 9722 | 216 | $0.0160 |
| 28 | 2026-12-10 23:48:14 | 10 rerun | claude-fable-5-2 | claude -p | review/after/raw/fable_z8ka49.json | ok | 12574 | 232 | $0.0636 |
| 29 | 2026-12-10 23:48:14 | 10 rerun | claude-sonnet-5-5 | claude -p | review/after/raw/sonnet_z8ka49.json | ok | 9710 | 200 | $0.0158 |
| 30 | 2026-12-10 23:48:14 | 10 rerun | claude-opus-5-5 | claude -p | review/after/raw/opus_z8ka49.json | ok | 9856 | 212 | $0.0318 |
| 31 | 2026-12-10 23:48:16 | 10 rerun | claude-fable-5-2 | claude -p | review/after/raw/fable_jsrfq3.json | error: no weakest point | 12578 | 237 | $0.0638 |
| 32 | 2026-12-10 23:48:18 | 10 rerun | claude-sonnet-5-5 | claude -p | review/after/raw/sonnet_jsrfq3.json | ok | 9722 | 205 | $0.0158 |
| 33 | 2026-12-10 23:48:19 | 10 rerun | claude-fable-5-2 | claude -p | review/after/raw/fable_d4texg.json | ok | 12562 | 212 | $0.0626 |
| 34 | 2026-12-10 23:48:19 | 10 rerun | claude-opus-5-5 | claude -p | review/after/raw/opus_d4texg.json | ok | 9851 | 194 | $0.0314 |
| 35 | 2026-12-10 23:48:20 | 10 rerun | claude-opus-5-5 | claude -p | review/after/raw/opus_jsrfq3.json | ok | 9864 | 343 | $0.0344 |
| 36 | 2026-12-10 23:48:22 | 10 rerun | claude-sonnet-5-5 | claude -p | review/after/raw/sonnet_d4texg.json | ok | 9706 | 199 | $0.0157 |
| 37 | 2026-12-10 23:48:23 | 10 rerun | claude-fable-5-2 | claude -p | review/after/raw/fable_pqt9qx.json | ok | 12578 | 215 | $0.0629 |
| 38 | 2026-12-10 23:48:24 | 10 rerun | claude-sonnet-5-5 | claude -p | review/after/raw/sonnet_pqt9qx.json | ok | 9722 | 210 | $0.0159 |
| 39 | 2026-12-10 23:48:24 | 10 rerun | claude-opus-5-5 | claude -p | review/after/raw/opus_pqt9qx.json | ok | 9864 | 216 | $0.0319 |
| 40 | 2026-12-10 23:48:26 | 10 rerun | claude-fable-5-2 | claude -p | review/after/raw/fable_vy6dvg.json | ok | 12578 | 220 | $0.0631 |
| 41 | 2026-12-10 23:48:28 | 10 rerun | claude-fable-5-2 | claude -p | review/after/raw/fable_s4mtef.json | ok | 12574 | 205 | $0.0625 |
| 42 | 2026-12-10 23:48:28 | 10 rerun | claude-sonnet-5-5 | claude -p | review/after/raw/sonnet_vy6dvg.json | ok | 9722 | 207 | $0.0159 |
| 43 | 2026-12-10 23:48:29 | 10 rerun | claude-opus-5-5 | claude -p | review/after/raw/opus_vy6dvg.json | ok | 9864 | 355 | $0.0347 |
| 44 | 2026-12-10 23:48:30 | 10 rerun | claude-opus-5-5 | claude -p | review/after/raw/opus_s4mtef.json | ok | 9856 | 214 | $0.0318 |
| 45 | 2026-12-10 23:48:32 | 10 rerun | claude-sonnet-5-5 | claude -p | review/after/raw/sonnet_s4mtef.json | ok | 9710 | 202 | $0.0158 |
| 46 | 2026-12-10 23:48:32 | 10 rerun | claude-fable-5-2 | claude -p | review/after/raw/fable_6juf8e.json | ok | 12572 | 217 | $0.0629 |
| 47 | 2026-12-10 23:48:34 | 10 rerun | claude-sonnet-5-5 | claude -p | review/after/raw/sonnet_6juf8e.json | ok | 9712 | 218 | $0.0159 |
| 48 | 2026-12-10 23:48:35 | 10 rerun | claude-opus-5-5 | claude -p | review/after/raw/opus_6juf8e.json | ok | 9858 | 397 | $0.0355 |
| 49 | 2026-12-10 23:48:36 | 10 rerun | claude-fable-5-2 | claude -p | review/after/raw/fable_qfkdqj.json | ok | 12578 | 212 | $0.0628 |
| 50 | 2026-12-10 23:48:36 | 10 rerun | claude-opus-5-5 | claude -p | review/after/raw/opus_qfkdqj.json | ok | 9864 | 210 | $0.0318 |
| 51 | 2026-12-10 23:48:38 | 10 rerun | claude-sonnet-5-5 | claude -p | review/after/raw/sonnet_qfkdqj.json | ok | 9722 | 214 | $0.0159 |
| 52 | 2026-12-10 23:48:39 | 10 rerun | claude-fable-5-2 | claude -p | review/after/raw/fable_9yk3rj.json | ok | 12580 | 220 | $0.0631 |
| 53 | 2026-12-10 23:48:40 | 10 rerun | claude-sonnet-5-5 | claude -p | review/after/raw/sonnet_9yk3rj.json | ok | 9720 | 198 | $0.0158 |
| 54 | 2026-12-10 23:48:40 | 10 rerun | claude-opus-5-5 | claude -p | review/after/raw/opus_9yk3rj.json | ok | 9866 | 224 | $0.0320 |
| 55 | 2026-12-10 23:48:43 | 10 rerun | claude-fable-5-2 | claude -p | review/after/raw/fable_qkw8v6.json | ok | 12578 | 222 | $0.0632 |
| 56 | 2026-12-10 23:48:44 | 10 rerun | claude-sonnet-5-5 | claude -p | review/after/raw/sonnet_qkw8v6.json | ok | 9722 | 210 | $0.0159 |
| 57 | 2026-12-10 23:48:44 | 10 rerun | claude-fable-5-2 | claude -p | review/after/raw/fable_kc6n73.json | ok | 12574 | 212 | $0.0628 |
| 58 | 2026-12-10 23:48:46 | 10 rerun | claude-opus-5-5 | claude -p | review/after/raw/opus_qkw8v6.json | ok | 9864 | 444 | $0.0364 |
| 59 | 2026-12-10 23:48:48 | 10 rerun | claude-sonnet-5-5 | claude -p | review/after/raw/sonnet_kc6n73.json | ok | 9710 | 195 | $0.0157 |
| 60 | 2026-12-10 23:48:48 | 10 rerun | claude-fable-5-2 | claude -p | review/after/raw/fable_n5w6e7.json | ok | 12578 | 217 | $0.0630 |
| 61 | 2026-12-10 23:48:48 | 10 rerun | claude-opus-5-5 | claude -p | review/after/raw/opus_kc6n73.json | ok | 9856 | 385 | $0.0352 |
| 62 | 2026-12-10 23:48:51 | 10 rerun | claude-opus-5-5 | claude -p | review/after/raw/opus_n5w6e7.json | ok | 9864 | 316 | $0.0339 |
| 63 | 2026-12-10 23:48:52 | 10 rerun | claude-sonnet-5-5 | claude -p | review/after/raw/sonnet_n5w6e7.json | ok | 9722 | 196 | $0.0158 |
| 64 | 2026-12-10 23:48:53 | 10 rerun | claude-fable-5-2 | claude -p | review/after/raw/fable_gzjd2f.json | ok | 12578 | 209 | $0.0627 |
| 65 | 2026-12-10 23:48:54 | 10 rerun | claude-opus-5-5 | claude -p | review/after/raw/opus_gzjd2f.json | ok | 9864 | 393 | $0.0354 |
| 66 | 2026-12-10 23:48:55 | 10 rerun | claude-sonnet-5-5 | claude -p | review/after/raw/sonnet_gzjd2f.json | ok | 9722 | 211 | $0.0159 |
| 67 | 2026-12-10 23:48:56 | 10 rerun | claude-fable-5-2 | claude -p | review/after/raw/fable_rgq4rb.json | ok | 12578 | 215 | $0.0629 |
| 68 | 2026-12-10 23:48:57 | 10 rerun | claude-opus-5-5 | claude -p | review/after/raw/opus_rgq4rb.json | ok | 9864 | 227 | $0.0321 |
| 69 | 2026-12-10 23:48:58 | 10 rerun | claude-sonnet-5-5 | claude -p | review/after/raw/sonnet_rgq4rb.json | ok | 9722 | 214 | $0.0159 |
| 70 | 2026-12-10 23:48:59 | 10 rerun | claude-fable-5-2 | claude -p | review/after/raw/fable_erguwy.json | ok | 12562 | 207 | $0.0624 |
| 71 | 2026-12-10 23:49:00 | 10 rerun | claude-opus-5-5 | claude -p | review/after/raw/opus_erguwy.json | ok | 9851 | 209 | $0.0317 |
| 72 | 2026-12-10 23:49:01 | 10 rerun | claude-sonnet-5-5 | claude -p | review/after/raw/sonnet_erguwy.json | ok | 9706 | 198 | $0.0157 |
| 73 | 2026-12-10 23:49:18 | 10 rerun | claude-fable-5-2 | claude -p | review/after/raw/fable_jsrfq3.json | ok | 12583 | 228 | $0.0458 |

## Step 11: destruction clip and full rebuild

No API calls. Rigid-body bake in the live session (~8 s per bake), Cycles on the local GPU (OptiX):
330 frames at 1920x1080 in 1,759 s (5.3 s a frame on average), encoded in 10 s. Rebuild from an empty scene: 53.5 s.

## Step 11b: destruction clip, second pass

No API calls. The CC0 environment (Poly Haven `quarry_03` HDRI, `gravelly_sand` scan) is a free download
(~33 MB, `tools/fetch_env.py`). Rigid-body bake ~21 s per bake (the truck is now a free compound body on
sprung wheels; ~240 dynamic bodies); Cycles on the local GPU (OptiX): 330 frames at 1920x1080 in 2,267 s
(6.6 s a frame on average), encoded in 13 s. The first clip is kept as `render/destruction_clip_v1.mp4`.

## Homework kit (`homework/`)

No API calls. Every check runs on the CPU in background Blender (factory settings, no Cycles or EEVEE):
about 3 s per run of `check.py`. Tested on 39 objects (38 door variants with different seeds, one crate)
plus four deliberately broken door scripts, each red where it should be.

## Project totals

Only the OpenAI calls were billed. The panel rounds ran through `claude -p` on the subscription: their
`total_cost_usd` is what those calls would cost at API prices, not money spent.

| step | calls | billed | at API prices (subscription, not billed) |
|---|---|---|---|
| 3 concept (OpenAI gpt-image-2) | 3 | $0.3564 | - |
| 9 panel (claude -p) | 121 | - | $4.5065 (one call's cost was not reported) |
| 10 rerun (claude -p) | 73 | - | $2.7954 |
| 11 clip | 0 | - | - |
| 11b clip, second pass | 0 | - | - |
| homework kit | 0 | - | - |
| **all** | **197** | **$0.3564** | **$7.3019** |

Time (from the project's Claude Code session timestamps, UTC): 2026-12-09 09:11 to 2026-12-11 00:58, 39.8 h on
the clock; 9.6 h active (gaps longer than 10 minutes left out, so long unattended bakes and renders count only
while they were watched). The table counts the calls the project's scripts made, not the Claude Code session's own usage.
