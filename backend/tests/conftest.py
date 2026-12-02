import pytest
from django.core.management import call_command
from rest_framework.test import APIClient

from apps.accounts.models import Role, User
from apps.lcm.models import Building, Unit, Tenant


@pytest.fixture(autouse=True)
def _db(db):
    call_command("seed_rbac")


def make_user(username, role, pw="Passw0rd1"):
    r = Role.objects.get(name=role)
    u = User.objects.create_user(username, password=pw, name=username, main_role=r, status="启用",
                                 must_change_password=False)
    u.roles.add(r)
    return u


@pytest.fixture
def client_for():
    def _make(role, username=None, client="web"):
        username = username or f"u_{role}"
        make_user(username, role)
        c = APIClient()
        r = c.post("/api/v1/auth/login", {"username": username, "password": "Passw0rd1", "client": client}, format="json")
        assert r.status_code == 200, r.content
        c.credentials(HTTP_AUTHORIZATION=f"Bearer {r.data['token']}")
        return c

    return _make


@pytest.fixture
def seed_units():
    b = Building.objects.create(building_id="B-03", building_name="3 号楼")
    units = [Unit.objects.create(unit_id=f"3|A|{r}", building=b, block="A", room=str(r), floor_num=12, rent_area=a)
             for r, a in (("1203", 168), ("1204", 80))]
    t = Tenant.objects.create(tenant_id="T-00001", name="客户A", tenant_type="公司", credit_code="91310000MA1K00001X",
                              kyc_status="通过", phone="13800000001")
    return units, t
