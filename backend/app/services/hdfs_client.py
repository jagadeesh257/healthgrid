"""Apache HDFS WebHDFS archival service with local staging fallback."""

import json
import os
import uuid
from datetime import datetime, timezone

import httpx
from sqlalchemy.orm import Session

from app.config import settings
from app.db.models import HdfsArchiveLog


def archive_batch_to_hdfs(
    db: Session,
    dataset: str,
    records: list[dict],
) -> HdfsArchiveLog:
    """Write a JSON-lines batch to HDFS via WebHDFS, falling back to local staging if offline."""
    now = datetime.now(timezone.utc)
    date_partition = now.strftime("%Y-%m-%d")
    filename = f"{dataset}_{now.strftime('%H%M%S')}_{uuid.uuid4().hex[:6]}.jsonl"
    hdfs_rel_path = f"{settings.hdfs_base_path}/{dataset}/dt={date_partition}/{filename}"
    payload = "\n".join(json.dumps(r, default=str) for r in records) + "\n"

    storage_backend = "local_staging"
    try:
        create_url = (
            f"{settings.hdfs_namenode_url.rstrip('/')}/webhdfs/v1{hdfs_rel_path}"
            f"?op=CREATE&overwrite=true&user.name={settings.hdfs_user}"
        )
        with httpx.Client(timeout=2.5, follow_redirects=False) as client:
            init_resp = client.put(create_url)
            if init_resp.status_code in (307, 201) and "Location" in init_resp.headers:
                put_resp = client.put(init_resp.headers["Location"], content=payload.encode("utf-8"))
                if put_resp.status_code in (200, 201):
                    storage_backend = "webhdfs"
    except Exception:
        storage_backend = "local_staging"

    if storage_backend == "local_staging":
        local_dir = os.path.join(settings.hdfs_staging_dir, dataset, f"dt={date_partition}")
        os.makedirs(local_dir, exist_ok=True)
        local_file = os.path.join(local_dir, filename)
        with open(local_file, "w", encoding="utf-8") as fh:
            fh.write(payload)

    log_entry = HdfsArchiveLog(
        id=f"HDFS-{uuid.uuid4().hex[:10].upper()}",
        dataset=dataset,
        hdfs_path=hdfs_rel_path,
        record_count=len(records),
        storage_backend=storage_backend,
    )
    db.add(log_entry)
    return log_entry
