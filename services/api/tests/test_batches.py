def test_batch_creates_one_job_per_item_sharing_a_batch_id(
    authed_client, local_mode, no_auto_start
):
    items = [
        {"query": f"dentist {i}", "region": "US", "source": "gmaps", "limit": 5}
        for i in range(10)
    ]
    resp = authed_client.post("/api/batches", json={"items": items})
    assert resp.status_code == 202
    data = resp.json()
    assert "batch_id" in data
    assert len(data["jobs"]) == 10
    batch_id = data["batch_id"]
    assert all(job.get("batch_id") == batch_id for job in data["jobs"])
    assert len(no_auto_start) == 10


def test_batch_rejects_more_than_25_items(authed_client, local_mode):
    items = [
        {"query": f"dentist {i}", "region": "US", "source": "gmaps", "limit": 5}
        for i in range(26)
    ]
    resp = authed_client.post("/api/batches", json={"items": items})
    assert resp.status_code == 422


def test_batch_rejects_the_whole_request_on_one_invalid_item(
    authed_client, local_mode
):
    items = [
        {"query": "valid dentist", "region": "US", "source": "gmaps", "limit": 5},
        {"query": "", "region": "US", "source": "gmaps", "limit": 5},
    ]
    resp = authed_client.post("/api/batches", json={"items": items})
    assert resp.status_code == 422

    list_resp = authed_client.get("/api/jobs")
    assert list_resp.status_code == 200
    assert list_resp.json()["total"] == 0


def test_jobs_filter_by_batch_id(authed_client, local_mode, no_auto_start):
    resp1 = authed_client.post(
        "/api/batches",
        json={
            "items": [
                {"query": "plumber", "region": "GB", "source": "gmaps", "limit": 5}
            ]
        },
    )
    assert resp1.status_code == 202
    batch1_id = resp1.json()["batch_id"]

    resp2 = authed_client.post(
        "/api/batches",
        json={
            "items": [
                {"query": "electrician", "region": "US", "source": "gmaps", "limit": 5}
            ]
        },
    )
    assert resp2.status_code == 202
    batch2_id = resp2.json()["batch_id"]

    filtered = authed_client.get(f"/api/jobs?batch_id={batch1_id}")
    assert filtered.status_code == 200
    data = filtered.json()
    assert data["total"] == 1
    assert data["jobs"][0]["batch_id"] == batch1_id
    assert data["jobs"][0]["query"] == "plumber"


def test_batch_leads_returns_leads_across_batch_jobs_and_404_when_missing(
    authed_client, local_mode, no_auto_start
):
    import jobs as jobs_module

    resp = authed_client.post(
        "/api/batches",
        json={
            "items": [
                {"query": "solar", "region": "KE", "source": "gmaps", "limit": 5},
                {"query": "plumbing", "region": "KE", "source": "gmaps", "limit": 5},
            ]
        },
    )
    assert resp.status_code == 202
    batch_id = resp.json()["batch_id"]
    job1_id = resp.json()["jobs"][0]["id"]
    job2_id = resp.json()["jobs"][1]["id"]

    jobs_module._save_leads(
        "test_tenant",
        job1_id,
        "solar",
        [{"Business Name": "Solar One", "Website": "https://solar1.co.ke", "Phone": "0700000001", "Region": "KE"}],
    )
    jobs_module._save_leads(
        "test_tenant",
        job2_id,
        "plumbing",
        [{"Business Name": "Plumb Two", "Website": "https://plumb2.co.ke", "Phone": "0700000002", "Region": "KE"}],
    )

    leads_resp = authed_client.get(f"/api/batches/{batch_id}/leads")
    assert leads_resp.status_code == 200
    payload = leads_resp.json()
    assert payload["batch_id"] == batch_id
    assert len(payload["jobs"]) == 2
    assert [lead["business_name"] for lead in payload["leads"]] == ["Solar One", "Plumb Two"]

    missing_resp = authed_client.get("/api/batches/nonexistent-batch/leads")
    assert missing_resp.status_code == 404


def test_batch_cancel_cancels_queued_jobs_and_preserves_terminal_jobs(
    authed_client, local_mode, no_auto_start
):
    import jobs as jobs_module

    resp = authed_client.post(
        "/api/batches",
        json={
            "items": [
                {"query": "solar", "region": "KE", "source": "gmaps", "limit": 5},
                {"query": "plumbing", "region": "KE", "source": "gmaps", "limit": 5},
            ]
        },
    )
    assert resp.status_code == 202
    batch_id = resp.json()["batch_id"]
    job1_id = resp.json()["jobs"][0]["id"]
    job2_id = resp.json()["jobs"][1]["id"]

    jobs_module._save_leads(
        "test_tenant",
        job1_id,
        "solar",
        [{"Business Name": "Solar One", "Website": "https://solar1.co.ke", "Phone": "0700000001", "Region": "KE"}],
    )

    cancel_resp = authed_client.post(f"/api/batches/{batch_id}/cancel")
    assert cancel_resp.status_code == 200
    statuses = {job["id"]: job["status"] for job in cancel_resp.json()["jobs"]}
    assert statuses[job1_id] == "succeeded"
    assert statuses[job2_id] == "cancelled"

    missing_resp = authed_client.post("/api/batches/nonexistent-batch/cancel")
    assert missing_resp.status_code == 404
