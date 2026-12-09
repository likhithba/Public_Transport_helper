## Individual Contribution Report — Keshav Kumar Kashyap (2025AA05007)

## 1. Owned Modules & Responsibilities
•  Synthetic Dataset (data/generate_dataset.py): Worked on extending the existing transport dataset by adding two new stops, Hosa Road (HOS) and Bommasandra (BOM2). Also added a new route B107 connecting Hosa Road, Electronic City and Bommasandra. The corresponding inbound route and schedule data were also generated.
•	Route Service (src/route_service.py): Worked on route lookup functionality and implemented get_route_details() to retrieve route information, directions, schedules and fare details. Verified that B107 works in both directions.
•	Schedule Service (src/schedule_service.py): Worked on the schedule lookup functionality to support retrieving transport schedule information for user journeys.
•	NVIDIA LLM Client (src/llm_client.py): Implemented the NVIDIA LLM client using the OpenAI-compatible API. Added configuration handling, API response processing, error handling and JSON response validation. Also improved the client to retry once when the response contains invalid JSON.
•	Dataset Validation (scripts/validate_dataset.py, tests/test_dataset_validation.py): Worked on dataset integrity checks to identify invalid route-stop references, incorrect stop sequences, trips outside service hours, duplicate stop aliases, incorrect inbound routes and unreachable stops.
•	Network Coverage Experiment (scripts/network_coverage.py, evidence/network_coverage.md): Developed and executed an experiment to compare transport network connectivity before and after adding the new route and stops.
•	NVIDIA NLU Evaluation (scripts/eval_nlu.py, evidence/nlu_comparison.md): Executed a live comparison between the deterministic rules parser and NVIDIA LLM parser using the labelled NLU dataset.
•	Cross-Module Code Review (docs/reviews/keshav_review.md): Reviewed src/validators.py, identified input validation edge cases, tested the issues and documented findings and recommendations for the respective module owner.

## 2. Report Paragraph (Summary of Work)
My main responsibility in this project was working on the transport dataset, route and schedule functionality, NVIDIA LLM integration and dataset validation.
I extended the existing synthetic dataset by adding Hosa Road and Bommasandra as new stops and introduced a new route B107 through Electronic City. I also worked on route detail lookup and verified that the new route is available in both directions.
For the NVIDIA integration, I implemented the LLM client using the OpenAI-compatible API. I added JSON response validation and retry handling so that the client can make one additional attempt when it receives an invalid JSON response. I also added unit tests to verify the response handling, configured timeout and error scenarios.
I worked on dataset validation to make sure that the generated transport data follows the expected structure and rules. This included checking stop aliases, route offsets, trip service hours, inbound and outbound route sequences and network reachability.
I also performed a network coverage experiment using the existing RouteService.find_routes() implementation. Before adding B107, all 306 ordered stop pairs were reachable. After adding the two new stops and B107, 344 out of 380 pairs were reachable, giving 90.53% reachability. The new route added 38 reachable journeys, but 36 journeys remained unreachable because the new endpoints were not sufficiently connected to the existing network. I documented these results and possible improvements.
For NLU evaluation, I executed the live NVIDIA model comparison using 65 labelled utterances, including a 15-utterance holdout set. The rules parser achieved 96.9% overall intent accuracy and 89.2% exact-frame accuracy. The NVIDIA LLM parser achieved 86.2% intent accuracy and 78.5% exact-frame accuracy. On the holdout set, both achieved 86.7% intent accuracy. I also compared their response latency and documented the results.
Apart from my assigned development work, I reviewed the validators module and shared the issues I identified with the respective team member. During final verification, the complete project test suite passed 127 tests, and the six dataset validation tests also passed independently.

## 3. Technical Challenge Resolved
One of the main challenges I faced was understanding how adding new stops and routes affects the overall connectivity of the transport network.
Initially, the new B107 route connected Hosa Road and Bommasandra through Electronic City. However, adding a route does not always mean that passengers can reach every other stop from these new locations.
To understand this properly, I used the existing route lookup implementation and checked every ordered pair of distinct stops. I allowed direct journeys and up to one transfer. I also reconstructed the previous network by excluding the newly added route and stops so that I could compare both versions.
The result showed that the network had 100% reachability before the change and 90.53% after adding the new route and stops. I investigated the unreachable journeys and found that they were related to the limited connectivity of Hosa Road and Bommasandra with the wider network. I documented this instead of showing only the increase in the number of stops and routes.
Another challenge was handling invalid responses from the NVIDIA API. Sometimes an API response may not contain valid JSON, even when JSON output is requested. To handle this, I updated the client to validate the returned JSON and retry once if the response is invalid. I added unit tests using mocked responses to verify that the retry and error-handling logic work as expected.
These tasks helped me understand the importance of testing the actual implementation instead of assuming that the expected output will always be correct.

## 4. Commit IDs
The following commits represent my contributions on the keshav/network-quality branch:
•	a800fb2 — Add network quality improvements and NVIDIA LLM client
•	a58f611 — Add NVIDIA LLM client tests
•	b815e24 — Complete network quality and NVIDIA LLM integration
•	901fe2f — Add cross-module validators review
•	4740f5e — Update network quality task checklist
•	cb37184 — Validate route trip coverage and service hours
•	4232bb2 — Fix dataset validation execution and task file encoding
Additional changes to the NVIDIA client, its tests, route tests and evaluation evidence are included in the current working changes and will be recorded in a separate commit.

## 5. Individual AI-Use Declaration
•	Tool used: ChatGPT.
•	Purpose: I used ChatGPT as a supporting tool during development whenever I needed help understanding an issue, debugging an error, exploring an implementation approach, preparing additional test cases or improving technical documentation.
•	My actual contribution: The main development work for my assigned modules was carried out by me. I worked on the dataset extension, route and schedule functionality, NVIDIA LLM client, dataset validation, network coverage experiment and testing. I made the implementation decisions and integrated the changes into the project.
•	How AI was used: ChatGPT provided technical suggestions and guidance when required. I reviewed those suggestions and used them as a reference while working on the implementation. It was not a replacement for my development, testing or technical decisions.
•	Testing and verification: I personally executed the code, reviewed the changes, investigated errors and verified the outputs. The complete project test suite passed 127 tests, and the six dataset validation tests passed independently. I also executed the live NVIDIA API evaluation and checked the actual comparison results.


