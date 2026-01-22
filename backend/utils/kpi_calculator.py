from typing import List, Dict
from datetime import datetime, timedelta
from models.schemas import ScheduledJob, Job, MachineSchedule, KPIResult

def parse_time(t_str: str) -> datetime:
    # Assumes HH:MM format and current day
    now = datetime.now()
    t = datetime.strptime(t_str, "%H:%M").time()
    return now.replace(hour=t.hour, minute=t.minute, second=0, microsecond=0)

def calculate_kpis(schedules: Dict[str, List[ScheduledJob]], all_jobs: List[Job]) -> KPIResult:
    total_jobs = len(all_jobs)
    scheduled_jobs_count = sum(len(jobs) for jobs in schedules.values())
    
    total_tardiness = 0
    total_setup_time = 0
    machine_end_times = []
    
    job_map = {j.job_id: j for j in all_jobs}
    
    for machine_id, jobs in schedules.items():
        if not jobs:
            continue
            
        # Sort by start time just in case
        sorted_jobs = sorted(jobs, key=lambda x: parse_time(x.start_time))
        
        last_end = None
        
        for s_job in sorted_jobs:
            # Setup time calculation (simplified logic: gap between prev end and current start)
            if last_end:
                gap = (parse_time(s_job.start_time) - last_end).total_seconds() / 60
                if gap > 0 and s_job.is_setup: 
                     # If marked as setup, count it. 
                     # Alternatively, just sum gaps if we assume tight scheduling
                     total_setup_time += gap
            
            last_end = parse_time(s_job.end_time)
            
            # Tardiness
            original_job = job_map.get(s_job.job_id)
            if original_job and original_job.due_time:
                due = parse_time(original_job.due_time)
                end = parse_time(s_job.end_time)
                if end > due:
                    tardiness = (end - due).total_seconds() / 60
                    total_tardiness += tardiness
        
        if last_end:
            machine_end_times.append(last_end)

    # Makespan: Difference between earliest start (08:00 usually) and latest end
    # Simplified: Latest end time across all machines
    makespan = 0
    if machine_end_times:
        earliest_start = parse_time("08:00") # Assume shift start
        latest_end = max(machine_end_times)
        makespan = (latest_end - earliest_start).total_seconds() / 60

    # Bottleneck detection: Machine with latest end time or highest utilization
    # Here using simplistic 'latest end time'
    bottleneck_machine = "None"
    if schedules:
        # Find machine with most jobs or latest end
        bottleneck_machine = max(schedules.items(), key=lambda item: len(item[1]))[0]

    # Simple Score (Lower is better usually, but let's normalize to 0-100 where higher is better?)
    # Or just return raw metrics. The schema expectation is 'score: float'.
    # Let's make a simple synthetic score: 100 - (tardiness * 0.5) - (setup * 0.2)
    score = max(0.0, 100.0 - (total_tardiness * 0.5) - (total_setup_time * 0.1))

    return KPIResult(
        total_jobs=total_jobs,
        completed_jobs=scheduled_jobs_count,
        total_tardiness=int(total_tardiness),
        total_setup_time=int(total_setup_time),
        makespan=int(makespan),
        bottleneck_machine=bottleneck_machine,
        score=round(score, 2)
    )
