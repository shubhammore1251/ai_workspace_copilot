"""Legacy data-tool shim retained to avoid breaking external imports.
The retired Data Analyst agent is intentionally not exposed in the active workflow.
"""
def run_data_tool(*args, **kwargs):
    raise RuntimeError("The legacy Data Analyst tool is retired; use Support Tickets or Knowledge instead.")