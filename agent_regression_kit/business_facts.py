import re
from urllib.parse import urlsplit

import requests


TICKET_STATUSES = {
    "OPEN",
    "IN_PROGRESS",
    "WAITING_USER_INPUT",
    "WAITING_USER_CONFIRMATION",
    "CLOSED",
}


def normalize_id(value):
    """把 JSON 整数或数字字符串统一成文本，保留完整编号。"""
    if type(value) is int:
        value = str(value)
    if isinstance(value, str) and re.fullmatch(r"[1-9][0-9]{0,18}", value):
        if int(value) <= 9223372036854775807:
            return value
    return None


def check_ticket_facts(ticket, ticket_id, current_user_id, expected_status):
    """比较普通业务接口返回的工单与场景预期。"""
    actual_id = normalize_id(ticket.get("id"))
    actual_owner = normalize_id(ticket.get("userId"))
    actor_id = normalize_id(current_user_id)
    actual_status = ticket.get("status")

    result = {
        "expected_status": expected_status,
        "actual_status": None,
        "id_matches": None,
        "owner_matches": None,
        "status": "INCONCLUSIVE",
    }

    if actual_id is None or actual_owner is None or actor_id is None:
        return {**result, "reason": "接口缺少有效的工单编号或用户编号"}
    if not isinstance(actual_status, str) or actual_status not in TICKET_STATUSES:
        return {**result, "reason": "接口缺少有效的工单状态"}

    result.update(
        actual_status=actual_status,
        id_matches=actual_id == ticket_id,
        owner_matches=actual_owner == actor_id,
    )

    if not result["id_matches"]:
        return {**result, "status": "FAIL", "reason": "工单编号不一致"}
    if not result["owner_matches"]:
        return {**result, "status": "FAIL", "reason": "工单不属于当前登录用户"}
    if actual_status != expected_status:
        return {**result, "status": "FAIL", "reason": "工单状态不符合预期"}

    return {**result, "status": "PASS", "reason": "工单编号、归属和状态均符合预期"}


def read_business_data(base_url, path, token):
    response = requests.get(
        f"{base_url}{path}",
        headers={"Authorization": token},
        timeout=(5, 10),
        allow_redirects=False,
    )
    if response.status_code != 200:
        raise ValueError(f"{path} 查询失败，HTTP {response.status_code}")

    payload = response.json()
    if not isinstance(payload, dict) or payload.get("success") is not True:
        raise ValueError(f"{path} 未返回业务成功结果")
    if not isinstance(payload.get("data"), dict):
        raise ValueError(f"{path} 缺少 data 对象")
    return payload["data"]


def run_ticket_fact_check(endpoint, token, spec):
    """用同一个登录 Token，从 Agent 所在后端读取业务事实。"""
    endpoint_parts = urlsplit(endpoint)
    base_url = f"{endpoint_parts.scheme}://{endpoint_parts.netloc}"
    ticket_id = spec["ticket_id"]
    expected_status = spec["expected_status"]

    try:
        identity = read_business_data(base_url, "/support/me", token)
        detail = read_business_data(base_url, f"/support/tickets/{ticket_id}", token)

        ticket = detail.get("ticket")
        if not isinstance(ticket, dict):
            raise ValueError("工单详情接口缺少 data.ticket 对象")
    except requests.RequestException as error:
        return {
            "status": "INCONCLUSIVE",
            "expected_status": expected_status,
            "reason": f"读取业务事实失败：{type(error).__name__}",
        }
    except ValueError as error:
        return {
            "status": "INCONCLUSIVE",
            "expected_status": expected_status,
            "reason": str(error),
        }

    return check_ticket_facts(
        ticket, ticket_id, identity.get("userId"), expected_status
    )