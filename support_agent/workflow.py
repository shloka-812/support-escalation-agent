# support_agent/workflow.py

# Import the DSL builder first to expose it to modules that import support_agent.workflow
from support_agent.dsl import workflow

# Import the node definitions which will register themselves to the workflow builder
from support_agent.nodes.parser import parse_ticket_data
from support_agent.nodes.urgency import detect_urgency, escalate_immediately
from support_agent.nodes.security import security_checkpoint, block_ticket
from support_agent.nodes.classifier import classify_and_review, human_loop_node
from support_agent.nodes.status_updater import update_ticket_status, output_result

@workflow.graph(name="support_escalation_workflow")
def build_support_escalation_workflow():
    """Defines edges and compiles the ticket escalation workflow graph."""
    
    # 1. START -> parse_ticket_data
    workflow.edge('START', parse_ticket_data)
    
    # 2. parse_ticket_data -> detect_urgency
    workflow.edge(parse_ticket_data, detect_urgency)
    
    # 3. detect_urgency conditional routing
    workflow.edge(detect_urgency, escalate_immediately, route='CRITICAL')
    workflow.edge(detect_urgency, security_checkpoint, route='NORMAL')
    
    # 4. security_checkpoint conditional routing
    workflow.edge(security_checkpoint, block_ticket, route='UNSAFE')
    workflow.edge(security_checkpoint, classify_and_review, route='SAFE')
    
    # 5. classify_and_review -> human_loop_node
    workflow.edge(classify_and_review, human_loop_node)
    
    # 6. Terminal pathways merge into update_ticket_status
    workflow.edge(escalate_immediately, update_ticket_status)
    workflow.edge(block_ticket, update_ticket_status)
    workflow.edge(human_loop_node, update_ticket_status)
    
    # 7. update_ticket_status -> output_result
    workflow.edge(update_ticket_status, output_result)

# The graph decorator compiles build_support_escalation_workflow and returns a Workflow instance
root_agent = build_support_escalation_workflow
