# Data

Synthetic grocery orders placed on real residential buildings in London, and road travel times between them.
No customer data: every order is drawn at random (see `orders.py`).

| File | Contents |
|---|---|
| `london_n2000_d{1,2,3}.csv` | Three days of 2,000 orders: location, dwelling type, totes, time at the door, and the random numbers that set each order's preferred hour and window |
| `london_n400_d1.csv`, `.npz` | The demo day: the first 400 orders of day 1, and that block of its travel-time (s) and distance (m) matrices |
| `london_n2000_d*.npz` | Matrices of the 2,000-order days; not in git, written by `python orders.py --orders 2000 --day <d>` |

Contains information from [OpenStreetMap](https://www.openstreetmap.org/copyright) (© OpenStreetMap contributors),
which is made available here under the [Open Database License (ODbL)](https://opendatacommons.org/licenses/odbl/1-0/).
The files in this folder are a derivative database and are available under the ODbL. Order locations were drawn in
proportion to GHS-POP R2023A population (European Commission, Joint Research Centre,
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)).
