from typing import List, Dict
from datetime import timedelta
from collections import defaultdict
from langchain_groq import ChatGroq
from langchain_core.prompts import ChatPromptTemplate

from models.schemas import Job, MachineDowntime, ShiftConstraints, AgentResult, ScheduledJob
from utils.kpi_calculator import calculate_kpis, parse_time
from .base_agent import BaseAgent
from config import settings

class BottleneckAgent(BaseAgent):
    def __init__(self):
        super().__init__("Bottleneck Agent")
        self.llm = ChatGroq(
            api_key=settings.GROQ_API_KEY,
            model_name=settings.FAST_MODEL_NAME
        )

    async def optimize(
        self, 
        jobs: List[Job], 
        downtimes: List[MachineDowntime], 
        constraints: ShiftConstraints
    ) -> AgentResult:
        self.log("Optimizing for bottleneck relief...")
        
        # 1. Initial assignment (Greedy / Baseline)
        machine_loads = defaultdict(int) # machine_id -> total minutes
        schedules: Dict[str, List[ScheduledJob]] = defaultdict(list)
        
        # Sort jobs by processing time (Longest Processing Time first - LPT often good for makespan)
        # or Shortest Processing Time (SPT)
        # Let's use LPT for load balancing
        sorted_jobs = sorted(jobs, key=lambda x: x.processing_time, reverse=True)
        
        machine_states = {} # machine_id -> end_time
        shift_start = parse_time(constraints.start_time)

        for job in sorted_jobs:
            # Find machine with current MINIMUM load (minutes) or completion time
            # We want to balance LOADS, not just next available slot, but usually next available leads to balance.
            
            best_machine = None
            earliest_completion = None
            
            for m_id in job.machine_options:
                state = machine_states.get(m_id, {"end": shift_start, "prod": None})
                state_end = state["end"]
                last_p = state["prod"]
                
                setup = self.calculate_setup_time(last_p, job.product_type)
                
                # Check downtimes logic (simplified)
                actual_start = self._find_start_time(state_end, setup, job.processing_time, m_id, downtimes)
                completion = actual_start + timedelta(minutes=job.processing_time)
                
                if best_machine is None or completion < earliest_completion:
                    best_machine = m_id
                    earliest_completion = completion
            
            if best_machine:
                scheduled_job = ScheduledJob(
                    job_id=job.job_id,
                    machine_id=best_machine,
                    start_time=self._find_start_time(
                        machine_states.get(best_machine, {"end": shift_start, "prod": None})["end"], 
                        self.calculate_setup_time(machine_states.get(best_machine, {"end": shift_start, "prod": None})["prod"], job.product_type),
                        job.processing_time, 
                        best_machine, 
                        downtimes
                    ).strftime("%H:%M"),
                    end_time=earliest_completion.strftime("%H:%M"),
                    product_type=job.product_type
                )
                
                schedules[best_machine].append(scheduled_job)
                machine_states[best_machine] = {
                    "end": earliest_completion,
                    "prod": job.product_type
                }
                machine_loads[best_machine] += job.processing_time

        kpis = calculate_kpis(schedules, jobs)
        
        explanation = await self._generate_explanation(kpis, machine_loads)
        
        return AgentResult(
            agent_name=self.name,
            schedules=schedules,
            kpis=kpis,
            explanation=explanation,
            violations=[]
        )
        
    def _find_start_time(self, current_time, setup, duration, mid, downtimes):
        # reuse similar logic or import it
        start = current_time + timedelta(minutes=setup)
        dur_td = timedelta(minutes=duration)
        dts = sorted([d for d in downtimes if d.machine_id == mid], key=lambda x: x.start_time)
        for dt in dts:
            dt_s = parse_time(dt.start_time)
            dt_e = parse_time(dt.end_time)
            if dt_s <= start < dt_e: start = dt_e
            elif start < dt_s < (start + dur_td): start = dt_e
        return start

    async def _generate_explanation(self, kpis, loads):
        try:
            load_str = ", ".join([f"{k}: {v} min" for k,v in loads.items()])
            prompt = ChatPromptTemplate.from_template(
                """
                analyze the following schedule focusing on bottlenecks:
                Makespan: {makespan} minutes
                Machine Loads: {load_str}
                Bottleneck Machine: {bottleneck}
                
                The schedule balances load across machines while applying a 10-min setup penalty for product type switches.
                Explain how this distribution strategy helps overall efficiency.
                """
            )
            chain = prompt | self.llm
            res = await chain.ainvoke({
                "makespan": kpis.makespan,
                "load_str": load_str,
                "bottleneck": kpis.bottleneck_machine
            })
            return res.content
        except Exception as e:
            return f"Error generating explanation: {str(e)}"
