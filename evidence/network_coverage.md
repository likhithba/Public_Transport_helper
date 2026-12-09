# Network Reachability Report

## Methodology

- Uses the actual `RouteService.find_routes()` implementation.
- Checks every ordered pair of distinct stops.
- Allows direct journeys and up to one transfer.
- Uses mode `any`.
- Before B107 excludes B107-O, B107-I, HOS and BOM2.
- After B107 uses the current dataset.

## Results

| Metric | Before B107 | After B107 |
|---|---:|---:|
| Stops | 18 | 20 |
| Ordered pairs | 306 | 380 |
| Reachable pairs | 306 | 344 |
| Unreachable pairs | 0 | 36 |
| Reachability | 100.00% | 90.53% |

## Change

- Reachable pair change: +38
- Unreachable pair change: +36

## Unreachable journeys after B107

- AIR (Airport) -> BOM2 (Bommasandra)
- AIR (Airport) -> HOS (Hosa Road)
- BOM2 (Bommasandra) -> AIR (Airport)
- BOM2 (Bommasandra) -> HEB (Hebbal)
- BOM2 (Bommasandra) -> HSR (HSR Layout)
- BOM2 (Bommasandra) -> IND (Indiranagar)
- BOM2 (Bommasandra) -> KRP (KR Puram)
- BOM2 (Bommasandra) -> MAR (Marathahalli)
- BOM2 (Bommasandra) -> MGR (MG Road)
- BOM2 (Bommasandra) -> WHF (Whitefield)
- BOM2 (Bommasandra) -> YPR (Yeshwanthpur)
- HEB (Hebbal) -> BOM2 (Bommasandra)
- HEB (Hebbal) -> HOS (Hosa Road)
- HOS (Hosa Road) -> AIR (Airport)
- HOS (Hosa Road) -> HEB (Hebbal)
- HOS (Hosa Road) -> HSR (HSR Layout)
- HOS (Hosa Road) -> IND (Indiranagar)
- HOS (Hosa Road) -> KRP (KR Puram)
- HOS (Hosa Road) -> MAR (Marathahalli)
- HOS (Hosa Road) -> MGR (MG Road)
- HOS (Hosa Road) -> WHF (Whitefield)
- HOS (Hosa Road) -> YPR (Yeshwanthpur)
- HSR (HSR Layout) -> BOM2 (Bommasandra)
- HSR (HSR Layout) -> HOS (Hosa Road)
- IND (Indiranagar) -> BOM2 (Bommasandra)
- IND (Indiranagar) -> HOS (Hosa Road)
- KRP (KR Puram) -> BOM2 (Bommasandra)
- KRP (KR Puram) -> HOS (Hosa Road)
- MAR (Marathahalli) -> BOM2 (Bommasandra)
- MAR (Marathahalli) -> HOS (Hosa Road)
- MGR (MG Road) -> BOM2 (Bommasandra)
- MGR (MG Road) -> HOS (Hosa Road)
- WHF (Whitefield) -> BOM2 (Bommasandra)
- WHF (Whitefield) -> HOS (Hosa Road)
- YPR (Yeshwanthpur) -> BOM2 (Bommasandra)
- YPR (Yeshwanthpur) -> HOS (Hosa Road)


## Interpretation

Reachability measures whether the current routing algorithm can find a journey, not merely whether a stop appears on a route.
The before comparison reconstructs the previous network by excluding the B107 route and its two newly introduced stops.
The network had 100% reachability before the extension, with all 306 ordered stop pairs reachable. After adding B107 and the two new stops, 344 of 380 ordered pairs were reachable, reducing overall reachability to 90.53%.
The new B107 route connects Hosa Road and Bommasandra through Electronic City, adding 38 reachable journeys compared with the previous network. However, 36 ordered journeys became unreachable because the new route's endpoints are not sufficiently connected to the wider network.
This experiment shows that adding stops and routes increases network size but does not necessarily improve overall connectivity. Future improvements should focus on connecting the new endpoints to existing transport hubs.
All dataset values are synthetic demonstration data.
