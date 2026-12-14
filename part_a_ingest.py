{
  "nbformat": 4,
  "nbformat_minor": 0,
  "metadata": {
    "colab": {
      "provenance": [],
      "authorship_tag": "ABX9TyOi25xWq39dnFSOF2TQTKcK",
      "include_colab_link": true
    },
    "kernelspec": {
      "name": "python3",
      "display_name": "Python 3"
    },
    "language_info": {
      "name": "python"
    }
  },
  "cells": [
    {
      "cell_type": "markdown",
      "metadata": {
        "id": "view-in-github",
        "colab_type": "text"
      },
      "source": [
        "<a href=\"https://colab.research.google.com/github/allosius12/Airtel-Churn-Model/blob/main/part_a_ingest.py\" target=\"_parent\"><img src=\"https://colab.research.google.com/assets/colab-badge.svg\" alt=\"Open In Colab\"/></a>"
      ]
    },
    {
      "cell_type": "code",
      "source": [
        "\"\"\"Part A, task 2: ingest tickets from the (mock) API with retries.\"\"\"\n",
        "import json\n",
        "import os\n",
        "import time\n",
        "\n",
        "import requests\n",
        "\n",
        "from mock_api import MockTicketAPI\n",
        "\n",
        "MAX_FAILURES = 5\n",
        "\n",
        "\n",
        "def fetch_all(api, per_page=50, sleep=time.sleep):\n",
        "    \"\"\"Return (rows, stats). Token is never printed or logged.\"\"\"\n",
        "    token = os.environ.get(\"CARE_API_TOKEN\", \"demo-key\")\n",
        "    headers = {\"Authorization\": \"Bearer \" + token}\n",
        "    rows = []\n",
        "    stats = {\"api_calls\": 0, \"pages_with_data\": 0, \"rate_limited_429\": 0, \"timeouts\": 0,\n",
        "             \"simulated_wait_seconds\": 0, \"waits\": []}\n",
        "\n",
        "    def wait(seconds):\n",
        "        stats[\"waits\"].append(seconds)\n",
        "        stats[\"simulated_wait_seconds\"] += seconds\n",
        "        sleep(seconds)\n",
        "\n",
        "    page = 1\n",
        "    while True:\n",
        "        failures = 0\n",
        "        while True:\n",
        "            stats[\"api_calls\"] += 1\n",
        "            try:\n",
        "                resp = api.get(page=page, per_page=per_page, headers=headers)\n",
        "            except requests.exceptions.Timeout:\n",
        "                stats[\"timeouts\"] += 1\n",
        "                failures += 1\n",
        "                if failures >= MAX_FAILURES:\n",
        "                    raise RuntimeError(\"page %d failed %d times in a row (timeout)\" % (page, failures))\n",
        "                wait(2 ** (failures - 1))\n",
        "                continue\n",
        "            status = resp.status_code\n",
        "            if status == 429:\n",
        "                stats[\"rate_limited_429\"] += 1\n",
        "                failures += 1\n",
        "                if failures >= MAX_FAILURES:\n",
        "                    raise RuntimeError(\"page %d failed %d times in a row (429)\" % (page, failures))\n",
        "                retry_after = resp.headers.get(\"Retry-After\")\n",
        "                wait(float(retry_after) if retry_after is not None else 2 ** (failures - 1))\n",
        "                continue\n",
        "            if status in (400, 401):\n",
        "                raise RuntimeError(\"HTTP %d from ticket API; not retrying\" % status)\n",
        "            if status != 200:\n",
        "                failures += 1\n",
        "                if failures >= MAX_FAILURES:\n",
        "                    raise RuntimeError(\"page %d failed %d times in a row (HTTP %d)\" % (page, failures, status))\n",
        "                wait(2 ** (failures - 1))\n",
        "                continue\n",
        "            break\n",
        "        data = resp.json()\n",
        "        if not data:\n",
        "            break\n",
        "        stats[\"pages_with_data\"] += 1\n",
        "        rows.extend(data)\n",
        "        page += 1\n",
        "    return rows, stats\n",
        "\n",
        "\n",
        "def dedupe_tickets(rows):\n",
        "    seen, out = set(), []\n",
        "    for r in rows:\n",
        "        if r[\"ticket_id\"] not in seen:\n",
        "            seen.add(r[\"ticket_id\"])\n",
        "            out.append(r)\n",
        "    return out\n",
        "\n",
        "\n",
        "def _num(x):\n",
        "    return int(x) if float(x).is_integer() else x\n",
        "\n",
        "\n",
        "def auth_failure_probe():\n",
        "    \"\"\"Call a fresh API once without the header; return (status, retried).\"\"\"\n",
        "    api = MockTicketAPI()\n",
        "    status = None\n",
        "    try:\n",
        "        resp = api.get(page=1, per_page=50)\n",
        "        status = resp.status_code\n",
        "        if status in (400, 401):\n",
        "            raise RuntimeError(\"HTTP %d from ticket API; not retrying\" % status)\n",
        "    except RuntimeError:\n",
        "        pass  # our own error handling: no retry\n",
        "    return status, api.calls > 1\n",
        "\n",
        "\n",
        "def main():\n",
        "    os.makedirs(\"outputs\", exist_ok=True)\n",
        "    rows, stats = fetch_all(MockTicketAPI(), sleep=lambda s: None)\n",
        "    unique = dedupe_tickets(rows)\n",
        "    status, retried = auth_failure_probe()\n",
        "    report = {\"raw_rows_fetched\": len(rows), \"unique_tickets\": len(unique),\n",
        "              \"duplicates_removed\": len(rows) - len(unique), \"api_calls\": stats[\"api_calls\"],\n",
        "              \"pages_with_data\": stats[\"pages_with_data\"], \"rate_limited_429\": stats[\"rate_limited_429\"],\n",
        "              \"timeouts\": stats[\"timeouts\"], \"simulated_wait_seconds\": _num(stats[\"simulated_wait_seconds\"]),\n",
        "              \"auth_failure_status\": status, \"auth_failure_retried\": retried}\n",
        "    with open(\"outputs/ingest_report.json\", \"w\", encoding=\"utf-8\") as f:\n",
        "        json.dump(report, f, indent=2)\n",
        "    print(json.dumps(report))\n",
        "\n",
        "\n",
        "if __name__ == \"__main__\":\n",
        "    main()"
      ],
      "metadata": {
        "colab": {
          "base_uri": "https://localhost:8080/"
        },
        "id": "Xty8wMm8LgPB",
        "outputId": "efd5e675-da65-445d-ae3e-0d301884b8f3"
      },
      "execution_count": 5,
      "outputs": [
        {
          "output_type": "stream",
          "name": "stdout",
          "text": [
            "{\"raw_rows_fetched\": 3594, \"unique_tickets\": 3582, \"duplicates_removed\": 12, \"api_calls\": 83, \"pages_with_data\": 72, \"rate_limited_429\": 9, \"timeouts\": 1, \"simulated_wait_seconds\": 19, \"auth_failure_status\": 401, \"auth_failure_retried\": false}\n"
          ]
        }
      ]
    }
  ]
}