import random
from datetime import datetime, timedelta
from typing import List
from .schemas import Job, JobPriority, MachineDowntime

PRODUCT_TYPES = ["P_A", "P_B", "P_C", "P_D"]
MACHINES = ["M1", "M2", "M3", "M4"]

def generate_random_jobs(count: int = 20, rush_probability: float = 0.2) -> List[Job]:
    jobs = []
    base_time = datetime.now().replace(hour=8, minute=0, second=0, microsecond=0)
    
    for i in range(count):
        # chance of rush order based on param
        is_rush = random.random() < rush_probability
        priority = JobPriority.RUSH if is_rush else JobPriority.NORMAL
        
        # Product type determines processing time range roughly
        p_type = random.choice(PRODUCT_TYPES)
        if p_type == "P_A":
            proc_time = random.randint(30, 60)
        elif p_type == "P_B":
            proc_time = random.randint(45, 90)
        else:
            proc_time = random.randint(20, 120)
            
        # Due time: 4 to 8 hours from shift start
        due_offset = random.randint(240, 480) 
        due_time = (base_time + timedelta(minutes=due_offset)).strftime("%H:%M")
        
        # Random subset of machines (1 to 3 machines compatible)
        num_machines = random.randint(1, 3)
        machines = random.sample(MACHINES, num_machines)
        
        job = Job(
            job_id=f"J{i+1:03d}",
            product_type=p_type,
            machine_options=machines,
            processing_time=proc_time,
            due_time=due_time,
            priority=priority
        )
        jobs.append(job)
        
    return jobs

def generate_random_downtime(count: int = 1) -> List[MachineDowntime]:
    downtimes = []
    # Generate requested number of downtime events
    for _ in range(count):
        machine = random.choice(MACHINES)
        # Random start between 9 AM and 2 PM
        start_hour = random.randint(9, 14)
        start_min = random.choice([0, 15, 30, 45])
        duration = random.randint(30, 90)
        
        start_dt = datetime.now().replace(hour=start_hour, minute=start_min, second=0)
        end_dt = start_dt + timedelta(minutes=duration)
        
        downtimes.append(MachineDowntime(
            machine_id=machine,
            start_time=start_dt.strftime("%H:%M"),
            end_time=end_dt.strftime("%H:%M"),
            reason=random.choice(["Maintenance", "Tool Breakage", "Calibration"])
        ))
    return downtimes
