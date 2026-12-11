"""P4 (owner 2026-12-11): keep trying to create the free Arm server until Oracle has capacity in London.

Runs every 5 minutes on renderlab-prompt (renderlab-armretry.timer) with a temporary Oracle API key in
/etc/renderlab/oci (root only). The shape is FIXED to Oracle's Always Free Arm allowance and checked before
every launch; nothing else can be created. Stops for good once the server exists (marker file).
The owner deletes the API key in the console afterwards.

  python3 arm_retry.py            one attempt round over all availability domains
  python3 arm_retry.py --dry-run  show what would be launched, launch nothing
"""
import json
import sys
import time
from pathlib import Path

NAME = "renderlab-arm"
SHAPE = "VM.Standard.A1.Flex"
OCPUS, MEMORY_GB = 2, 12              # inside Always Free (A1: 4 OCPU / 24 GB in total)
FREE_MAX = (4, 24)
SUBNET_NAME = "subnet-20261211-1355"
IMAGE_OS, IMAGE_VERSION, IMAGE_HINT = "Canonical Ubuntu", "24.04 Minimal aarch64", "Minimal-aarch64"
SSH_KEY = ("ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIHyeSjFhKfMGJm4iHIF/mIMNq11IJSm7J3vXx2+CurSy "
           "renderlab-oracle")
STATE = Path("/var/lib/renderlab-armretry")
CONFIG = "/etc/renderlab/oci/config"
CAPACITY_WORDS = ("out of capacity", "out of host capacity")


def check_free(shape, ocpus, memory):
    """Refuse anything that is not the free Arm shape within the free allowance."""
    if shape != SHAPE or not (0 < ocpus <= FREE_MAX[0]) or not (0 < memory <= FREE_MAX[1]):
        raise SystemExit(f"refused: {shape} {ocpus} OCPU / {memory} GB is not the Always Free Arm allowance")


def is_capacity_error(message):
    return any(w in (message or "").lower() for w in CAPACITY_WORDS)


def log(event, **kw):
    STATE.mkdir(parents=True, exist_ok=True)
    line = json.dumps({"t": int(time.time()), "event": event, **kw})
    with (STATE / "log.jsonl").open("a") as f:
        f.write(line + "\n")
    print(line)


def main(dry_run=False):
    if (STATE / "created").exists():
        print("already created; nothing to do")
        return 0
    import oci
    cfg = oci.config.from_file(CONFIG)
    tenancy = cfg["tenancy"]
    compute = oci.core.ComputeClient(cfg)
    net = oci.core.VirtualNetworkClient(cfg)
    ident = oci.identity.IdentityClient(cfg)

    existing = [i for i in compute.list_instances(tenancy, display_name=NAME).data
                if i.lifecycle_state not in ("TERMINATED", "TERMINATING")]
    if existing:
        (STATE / "created").write_text(existing[0].id)
        log("exists", id=existing[0].id, state=existing[0].lifecycle_state)
        return 0

    subnets = [s for s in net.list_subnets(tenancy).data if s.display_name == SUBNET_NAME]
    if len(subnets) != 1:
        raise SystemExit(f"expected one subnet {SUBNET_NAME}, found {len(subnets)}")
    images = sorted((i for i in compute.list_images(tenancy, operating_system=IMAGE_OS, shape=SHAPE,
                                                    lifecycle_state="AVAILABLE").data
                     if IMAGE_HINT in i.display_name and "24.04" in i.display_name),
                    key=lambda i: i.time_created, reverse=True)
    if not images:
        raise SystemExit("no Ubuntu 24.04 Minimal aarch64 image found")
    check_free(SHAPE, OCPUS, MEMORY_GB)

    for ad in ident.list_availability_domains(tenancy).data:
        details = oci.core.models.LaunchInstanceDetails(
            availability_domain=ad.name, compartment_id=tenancy, display_name=NAME, shape=SHAPE,
            shape_config=oci.core.models.LaunchInstanceShapeConfigDetails(ocpus=OCPUS, memory_in_gbs=MEMORY_GB),
            source_details=oci.core.models.InstanceSourceViaImageDetails(image_id=images[0].id),
            create_vnic_details=oci.core.models.CreateVnicDetails(subnet_id=subnets[0].id, assign_public_ip=True),
            metadata={"ssh_authorized_keys": SSH_KEY}, is_pv_encryption_in_transit_enabled=True)
        check_free(details.shape, details.shape_config.ocpus, details.shape_config.memory_in_gbs)
        if dry_run:
            log("dry-run", ad=ad.name, image=images[0].display_name, shape=SHAPE, ocpus=OCPUS, memory=MEMORY_GB)
            continue
        try:
            inst = compute.launch_instance(details).data
        except oci.exceptions.ServiceError as e:
            if is_capacity_error(e.message):
                log("no-capacity", ad=ad.name)
                continue
            if e.code == "LimitExceeded":  # this zone has no free Arm allowance for the account (AD-3)
                log("zone-limit", ad=ad.name)
                continue
            if e.status == 429:  # Oracle says slow down: stop this round, the timer tries again in 5 min
                log("rate-limited", ad=ad.name)
                return 0
            log("error", ad=ad.name, status=e.status, code=e.code, message=e.message[:200])
            return 1
        (STATE / "created").write_text(inst.id)
        log("created", ad=ad.name, id=inst.id)
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main(dry_run="--dry-run" in sys.argv))
