from app.agent.agent_executor import run_agent

print("\nFIRST QUERY")
response1 = run_agent(
    "What marks did --  get in DBMS?"
)
print(response1)

print("\nSECOND QUERY")
response2 = run_agent(
    "Is she studying good?"
)
print(response2)