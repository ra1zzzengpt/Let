"""Read-only system metrics, sampled in a worker only when a metric widget exists."""
from pathlib import Path
import csv
import os
import shutil
import subprocess
import time
from system_stats import cpu_snapshot, cpu_usage, memory_info

KINDS={'cpu','gpu','gpu_temperature','memory','disk','battery'}


def number(path):
    try:return float(Path(path).read_text().strip())
    except (OSError,ValueError):return None


def record(value='—',detail='Unavailable',fraction=None):
    return {'value':value,'detail':detail,'fraction':fraction}


def drm_clients():
    """Deduplicate open DRM clients; never read process arguments or environments."""
    clients={};deadline=time.monotonic()+.35
    for process in Path('/proc').iterdir():
        if time.monotonic()>deadline:break
        if not process.name.isdigit():continue
        try:
            if process.stat().st_uid!=os.getuid():continue
            for fd in (process/'fdinfo').iterdir():
                if time.monotonic()>deadline:break
                data=fd.read_text()
                if 'drm-client-id:' not in data:continue
                fields={k:v.strip() for line in data.splitlines() if ':' in line for k,v in [line.split(':',1)]}
                key=(fields.get('drm-pdev',fields.get('drm-driver','')),fields['drm-client-id'])
                engines={}
                for name,value in fields.items():
                    if name.startswith('drm-engine-') and not name.startswith('drm-engine-capacity-') and value.endswith(' ns'):
                        engine=name[len('drm-engine-'):]
                        engines[engine]=(int(value.split()[0]),max(1,int(fields.get('drm-engine-capacity-'+engine,'1'))))
                if engines:clients[key]=engines
        except (OSError,ValueError):continue
    return clients


def drm_delta(previous,current,seconds):
    engines={};next_sample={}
    for key,values in current.items():
        next_sample[key]={}
        for engine,(busy,capacity) in values.items():
            old=previous.get(key,{}).get(engine,(busy,capacity))[0]
            # Keep the high-water mark if the driver's cumulative counter regresses.
            next_sample[key][engine]=(max(old,busy),capacity)
            if key in previous:
                group=(key[0],engine)
                engines[group]=engines.get(group,0)+max(0,busy-old)/max(seconds,1e-6)/1e9/capacity
    return (min(1,max(engines.values())) if engines else None),next_sample


def gpu_temperature(root=Path('/sys/class/drm')):
    cards = sorted((p for p in root.glob('card[0-9]*') if p.name[4:].isdigit()),
                   key=lambda p: number(p/'device/boot_vga') != 1)
    for card in cards:
        for hw in sorted((card/'device/hwmon').glob('hwmon*')):
            for sensor in sorted(hw.glob('temp*_input')):
                try:
                    label = sensor.with_name(sensor.name.replace('_input', '_label')).read_text().strip()
                except OSError:
                    label = ''
                if label.lower() not in ('gpu', 'edge', 'gpu core', 'core') and not (not label and sensor.name == 'temp1_input'):
                    continue  # Do not silently substitute memory or junction temperatures.
                raw = number(sensor)
                if raw is not None and -40000 <= raw <= 150000:
                    return raw/1000, card.name + ' · ' + (label or 'GPU')
    if shutil.which('nvidia-smi'):
        value = float(subprocess.check_output(['nvidia-smi', '--query-gpu=temperature.gpu',
                      '--format=csv,noheader,nounits', '--id=0'], text=True, timeout=2))
        if -40 <= value <= 150:
            return value, 'NVIDIA · GPU 0'
    return None, 'No GPU sensor'


class Metrics:
    def __init__(self):self.cpu=None;self.clients={};self.gpu_time=None

    def sample(self,kinds):
        result={}
        for kind in kinds & KINDS:
            try:result[kind]=getattr(self,kind+'_sample')()
            except (OSError,ValueError,KeyError,subprocess.SubprocessError):result[kind]=record()
        return result

    def cpu_sample(self):
        current=cpu_snapshot(Path('/proc/stat').read_text())
        value=cpu_usage(self.cpu,current)['cpu'] if self.cpu is not None else None;self.cpu=current
        return record(f'{value:.0f}%' if value is not None else '…',f'{os.cpu_count()} threads · load {os.getloadavg()[0]:.2f}',None if value is None else value/100)

    def memory_sample(self):
        total,used,swap,swapused=memory_info(Path('/proc/meminfo').read_text())
        return record(f'{used/2**30:.1f} GiB',f'of {total/2**30:.1f} GiB · swap {swapused/2**30:.1f} GiB',used/total)

    def disk_sample(self):
        total,used,free=shutil.disk_usage('/')
        return record(f'{used/total*100:.0f}%',f'Root · {free/2**30:.0f} GiB free / {total/2**30:.0f} GiB',used/total)

    def battery_sample(self):
        batteries=[p for p in Path('/sys/class/power_supply').glob('*') if (p/'type').exists() and (p/'type').read_text().strip()=='Battery']
        for p in batteries:
            value=number(p/'capacity')
            if value is not None:return record(f'{value:.0f}%',(p/'status').read_text().strip()+' · '+p.name,value/100)
        return record('—','No battery')

    def gpu_temperature_sample(self):
        degrees, detail = gpu_temperature()
        if degrees is None:
            return record(detail=detail)
        return record(f'{degrees:.0f}°', detail, min(1, max(0, degrees/100)))

    def gpu_sample(self):
        # Prefer the boot/display GPU. Multi-GPU cards are not summed together.
        cards=sorted((p for p in Path('/sys/class/drm').glob('card[0-9]*') if '-' not in p.name),key=lambda p:number(p/'device/boot_vga')!=1)
        for card in cards:
            busy=number(card/'device/gpu_busy_percent')
            if busy is not None:
                used=number(card/'device/mem_info_vram_used');total=number(card/'device/mem_info_vram_total')
                detail=f'{card.name} · '+(f'VRAM {used/2**30:.1f}/{total/2**30:.1f} GiB' if used is not None and total else 'GPU load')
                return record(f'{busy:.0f}%',detail,busy/100)
        if shutil.which('nvidia-smi'):
            out=subprocess.check_output(['nvidia-smi','--query-gpu=utilization.gpu,memory.used,memory.total','--format=csv,noheader,nounits','--id=0'],text=True,timeout=2)
            busy,used,total=map(float,next(csv.reader(out.splitlines())))
            return record(f'{busy:.0f}%',f'GPU 0 · VRAM {used/1024:.1f}/{total/1024:.1f} GiB',busy/100)
        now=time.monotonic();current=drm_clients()
        if cards:
            pdev=(cards[0]/'device').resolve().name
            current={key:value for key,value in current.items() if key[0]==pdev}
        value,self.clients=drm_delta(self.clients,current,now-(self.gpu_time or now));self.gpu_time=now
        frequencies=[number(card/'gt_cur_freq_mhz') for card in cards]
        frequency=next((v for v in frequencies if v is not None),None)
        detail='User engines' if current else 'Load unavailable'
        if frequency is not None:detail+=f' · {frequency:.0f} MHz'
        return record(f'{value*100:.0f}%' if value is not None else '—',detail,value)
