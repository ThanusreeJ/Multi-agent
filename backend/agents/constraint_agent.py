from typing import List, Dict
from datetime import datetime
from models.schemas import Job, MachineDowntime, ShiftConstraints, AgentResult, ScheduledJob
from utils.kpi_calculator import parse_time
from .base_agent import BaseAgent

class ConstraintAgent(BaseAgent):
    def __init__(self):
        super().__init__("Constraint Agent")

    async def optimize(self, jobs, downtimes, constraints):
        # Constraint agent is usually a validator, but could also fix schedules.
        # For this architecture, we'll expose a validate method.
        # But to satisfy the interface, return empty result if called as optimizer.
        return AgentResult(
            agent_name=self.name,
            schedules={},
            kpis=None, # type: ignore
            explanation="Constraint Agent acts as multiple-validator.",
            violations=[]
        )

    def validate(
        self, 
        schedules: Dict[str, List[ScheduledJob]], 
        jobs: List[Job],
        downtimes: List[MachineDowntime],
        constraints: ShiftConstraints
    ) -> List[str]:
        violations = []
        shift_end = parse_time(constraints.end_time)
        shift_start = parse_time(constraints.start_time)
        
        job_map = {j.job_id: j for j in jobs}
        
        for m_id, job_list in schedules.items():
            for s_job in job_list:
                j_start = parse_time(s_job.start_time)
                j_end = parse_time(s_job.end_time)
                
                # Check shift limits
                if j_end > shift_end:
                    violations.append(f"Job {s_job.job_id} on {m_id} ends at {s_job.end_time}, after shift end {constraints.end_time}.")
                
                # Check machine compatibility
                original_job = job_map.get(s_job.job_id)
                if original_job and m_id not in original_job.machine_options:
                    violations.append(f"Job {s_job.job_id} assigned to incompatible machine {m_id}.")

                # Check downtime overlaps
                machine_downtimes = [dt for dt in downtimes if dt.machine_id == m_id]
                for dt in machine_downtimes:
                    dt_start = parse_time(dt.start_time)
                    dt_end = parse_time(dt.end_time)
                    
                    # Check for overlap
                    # Overlap exists if (StartA <= EndB) and (EndA >= StartB)
                    if j_start < dt_end and j_end > dt_start:
                        violations.append(f"Job {s_job.job_id} on {m_id} overlaps with downtime {dt.start_time}-{dt.end_time}.")
                        
        return violations
