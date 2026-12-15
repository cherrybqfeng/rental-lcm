"""业务模型。金额一律 DECIMAL(14,2)，单价 4 位小数，禁止浮点；删除用标记，不物理删除。"""
from decimal import Decimal

from django.db import models

M = dict(max_digits=14, decimal_places=2)
P = dict(max_digits=10, decimal_places=4)


class Building(models.Model):
    building_id = models.CharField(max_length=16, unique=True)  # B-NN
    building_name = models.CharField(max_length=64)
    handover_standard = models.CharField(max_length=8, default="标准")


class Unit(models.Model):
    STATUS = ["空置", "锁定", "在租", "退租中", "整备中"]
    unit_id = models.CharField(max_length=32, unique=True)  # 楼栋|幢|房号，如 3|A|1203
    building = models.ForeignKey(Building, on_delete=models.PROTECT)
    block = models.CharField(max_length=8)
    room = models.CharField(max_length=16)
    floor_num = models.SmallIntegerField()
    actual_area = models.DecimalField(null=True, blank=True, **M)
    rent_area = models.DecimalField(**M)
    area_type = models.CharField(max_length=8, default="建筑面积")
    list_price = models.DecimalField(null=True, blank=True, **P)
    unit_status = models.CharField(max_length=8, default="空置")
    is_deleted = models.BooleanField(default=False)  # 拆分/合并墓碑
    split_of = models.CharField(max_length=32, blank=True)

    class Meta:
        indexes = [models.Index(fields=["building", "floor_num"]), models.Index(fields=["unit_status"])]


class Entity(models.Model):
    """出租方主体。"""
    credit_code = models.CharField(max_length=18, unique=True)
    legal_entity = models.CharField(max_length=128)
    tax_point = models.DecimalField(max_digits=5, decimal_places=4, default=0)
    is_valid = models.BooleanField(default=True)


class BankAccount(models.Model):
    account_id = models.CharField(max_length=8, unique=True)  # BA+4
    entity = models.ForeignKey(Entity, on_delete=models.PROTECT)
    # 账号全文仅在此表存放；对外接口只回末 4 位（见 serializers.mask_account）
    bank_account = models.CharField(max_length=64, unique=True)
    bank = models.CharField(max_length=64)
    account_name = models.CharField(max_length=128)  # 须与 legal_entity 一致，禁个人账户
    is_default = models.BooleanField(default=False)
    is_valid = models.BooleanField(default=True)


class TaxRate(models.Model):
    """税率字典：可添加 / 编辑 / 停用；停用后不可被新合同选择，历史账单快照不受影响。"""
    code = models.CharField(max_length=16, unique=True)  # 如 T6
    label = models.CharField(max_length=32)  # 如 增值税 6%
    rate = models.DecimalField(max_digits=5, decimal_places=4)  # 存小数：0.06 = 6%
    description = models.CharField(max_length=200, blank=True)
    is_valid = models.BooleanField(default=True)
    sort_order = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["sort_order", "code"]


class Tenant(models.Model):
    tenant_id = models.CharField(max_length=16, unique=True)  # T-NNNNN
    name = models.CharField(max_length=128, db_index=True)
    tenant_base = models.CharField(max_length=128, blank=True)
    tenant_type = models.CharField(max_length=4, default="公司")
    contact = models.CharField(max_length=64, blank=True)
    phone = models.CharField(max_length=32, blank=True)
    email = models.CharField(max_length=128, blank=True)
    credit_code = models.CharField(max_length=18, blank=True)
    id_type = models.CharField(max_length=8, blank=True)
    id_no_masked = models.CharField(max_length=32, blank=True)  # 仅存脱敏值（末 4 位）
    legal_rep = models.CharField(max_length=64, blank=True)
    industry = models.CharField(max_length=32, blank=True)
    credit_level = models.CharField(max_length=1, default="B")
    kyc_status = models.CharField(max_length=8, default="未查")
    blacklist_flag = models.BooleanField(default=False)
    source_channel = models.CharField(max_length=32, blank=True)
    # 获客渠道为「中介」时绑定的具体中介：合同成交渠道由此带入，佣金只认此关联
    source_agent = models.ForeignKey("Agent", null=True, blank=True, on_delete=models.PROTECT,
                                     related_name="source_tenants")
    first_sign_date = models.DateField(null=True, blank=True)


class TenantContact(models.Model):
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="contacts")
    name = models.CharField(max_length=64)
    role = models.CharField(max_length=4)  # 签约 / 财务 / 对接 / 紧急
    phone = models.CharField(max_length=32)
    email = models.CharField(max_length=128, blank=True)
    is_default = models.BooleanField(default=False)
    is_valid = models.BooleanField(default=True)


class Agent(models.Model):
    agent_id = models.CharField(max_length=16, unique=True)  # A-YYYY-NN
    agent = models.CharField(max_length=64)
    agent_type = models.CharField(max_length=8, default="中介")
    svc_first = models.PositiveSmallIntegerField(default=45)
    svc_renew = models.PositiveSmallIntegerField(default=20)
    settle_cycle = models.CharField(max_length=4, default="季结")
    is_exclusive = models.BooleanField(default=False)
    protection_days = models.PositiveSmallIntegerField(default=180)
    # 中介费规则：每个中介独立配置，历史计提单保留出单时的金额与月数
    fee_months = models.DecimalField(max_digits=4, decimal_places=2, default=Decimal("1.50"))
    fee_renew_pct = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("50.00"))
    fee_gap_days = models.PositiveSmallIntegerField(default=90)
    # 合作状态与软删除：停用后不可被新合同选择；有业务记录的中介只能停用不能删除
    is_active = models.BooleanField(default=True)
    is_deleted = models.BooleanField(default=False)


class PayTermsDict(models.Model):
    """付款方式字典：押 X 付 Y 配置，管理员维护。"""
    code = models.CharField(max_length=16, unique=True)  # 如：押一付一、押三付三
    deposit_months = models.PositiveSmallIntegerField(default=1)  # X：押金月数
    cycle_months = models.PositiveSmallIntegerField(default=1)  # Y：付款周期月数
    description = models.CharField(max_length=100, blank=True)
    is_active = models.BooleanField(default=True)
    sort_order = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['sort_order', 'code']
        verbose_name = "付款方式"
        verbose_name_plural = "付款方式字典"
    created_by = models.CharField(max_length=64, blank=True)


class FreeModeDict(models.Model):
    """免租处理方式字典：前段不付 / 后段不付 / 平摊，算法按 code 绑定，管理员只维护文案与启停。"""
    ALGORITHMS = (("front_zero", "前X天/月不付"), ("back_zero", "最后X天/月不付"), ("spread", "平摊到每个月"))
    code = models.CharField(max_length=16, unique=True)
    label = models.CharField(max_length=32)
    algorithm = models.CharField(max_length=16, choices=ALGORITHMS)
    description = models.CharField(max_length=200, blank=True)
    is_active = models.BooleanField(default=True)
    sort_order = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["sort_order", "code"]
        verbose_name = "免租处理方式"
        verbose_name_plural = "免租处理方式字典"


class Contract(models.Model):
    LC = ["draft", "pending_sign", "signed", "leasing", "amended", "expired", "vacating", "terminated"]
    contract_no = models.CharField(max_length=16, unique=True)  # YYYY-NNN 或 YYYY-NNN-temp
    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT)
    agent = models.ForeignKey(Agent, null=True, blank=True, on_delete=models.PROTECT)
    contract_type = models.CharField(max_length=8, default="固定租期")
    template_version = models.CharField(max_length=8, default="V1.2")
    area = models.DecimalField(**M)                                  # 计租面积（房源拉入，不可修改）
    contract_area = models.DecimalField(null=True, blank=True, **M)  # 合同面积（手动录入）
    # 八个独立日期（禁止文本混装）
    sign_date = models.DateField()
    effective_date = models.DateField(null=True, blank=True)
    delivery_date = models.DateField(null=True, blank=True)
    acceptance_date = models.DateField(null=True, blank=True)
    fit_out_from = models.DateField(null=True, blank=True)
    fit_out_to = models.DateField(null=True, blank=True)
    free_start = models.DateField(null=True, blank=True)
    free_end = models.DateField(null=True, blank=True)
    rent_start = models.DateField()
    end_date = models.DateField()
    vacate_date = models.DateField(null=True, blank=True)
    # 商务
    price_day = models.DecimalField(**P)
    monthly_rent = models.DecimalField(**M)
    quarterly_rent = models.DecimalField(null=True, blank=True, **M)
    escalation_rate = models.DecimalField(max_digits=5, decimal_places=4, default=0)
    escalation_cap = models.DecimalField(max_digits=5, decimal_places=4, null=True, blank=True)
    escalation_base = models.CharField(max_length=8, default="上一年度租金")
    deposit_months = models.DecimalField(max_digits=3, decimal_places=1, default=3)
    deposit_amount = models.DecimalField(**M)
    pay_terms = models.CharField(max_length=8, default="押三付三")
    prop_unit_price = models.DecimalField(null=True, blank=True, **P)  # 物业单价（元/㎡/月，不含税）
    prop_area = models.DecimalField(null=True, blank=True, **M)        # 物业计算面积（㎡）
    prop_price_month = models.DecimalField(null=True, blank=True, **P)  # 派生：物业单价 × 计算面积
    prop_start_date = models.DateField(null=True, blank=True)  # 物业起算日
    prop_end_date = models.DateField(null=True, blank=True)    # 物业到期日，默认同租期到期日
    rent_free_mode = models.CharField(max_length=16, blank=True)
    rent_free_clawback = models.CharField(max_length=8, blank=True)
    # 应收计划免租口径：天数按日历月换算展示，算法由 FreeModeDict.code 绑定
    rent_free_days = models.PositiveSmallIntegerField(default=0)
    prop_free_days = models.PositiveSmallIntegerField(default=0)
    prop_free_mode = models.CharField(max_length=16, blank=True)
    rent_concessions = models.JSONField(default=list)
    # 快照（主数据调整不追溯）
    entity = models.ForeignKey(Entity, null=True, blank=True, on_delete=models.PROTECT)  # 合作主体；快照字段见 entity_name
    entity_name = models.CharField(max_length=128, blank=True)  # 签约时主体名称快照
    tax_rate = models.ForeignKey(TaxRate, null=True, blank=True, on_delete=models.PROTECT)  # 独立税率字典（覆盖主体默认税率）
    tax_point = models.DecimalField(max_digits=5, decimal_places=4, default=0)
    tax_included = models.BooleanField(default=False)  # 历史字段：已停用，金额口径固定为不含税
    need_invoice = models.BooleanField(default=False)  # 是否开票（开票信息标识，不改变不含税金额口径）
    account = models.ForeignKey(BankAccount, null=True, blank=True, on_delete=models.PROTECT)
    # 简化：收款账号快照仅存末 4 位，避免在合同上扩散账号全文
    account_tail = models.CharField(max_length=4, blank=True)
    sign_mode = models.CharField(max_length=8, default="paper")
    sign_status = models.CharField(max_length=8, default="unsigned")
    notice_address = models.CharField(max_length=200, blank=True)
    renew_notice_days = models.PositiveSmallIntegerField(default=60)
    risk_level = models.CharField(max_length=1, default="B")
    # 状态
    lc = models.CharField(max_length=14, default="draft", db_index=True)
    prev_lc = models.CharField(max_length=14, blank=True)
    plan_total = models.DecimalField(null=True, blank=True, **M)
    ner = models.DecimalField(null=True, blank=True, **P)
    concession_rate = models.DecimalField(max_digits=5, decimal_places=4, null=True, blank=True)
    # 四级单价（元/㎡·天，不含税）：合同→让利→成本→实际；让利单价口径同 ner，冗余存一份便于台账/报表取用
    unit_price_contract = models.DecimalField(null=True, blank=True, **P)     # ① 合同单价 = 标准公式推算
    unit_price_concession = models.DecimalField(null=True, blank=True, **P)   # ② 让利单价 = 扣免租折让后
    unit_price_cost = models.DecimalField(null=True, blank=True, **P)         # ③ 成本单价 = 扣佣金后
    unit_price_actual = models.DecimalField(null=True, blank=True, **P)       # ④ 实际单价 = 退租结算后
    remark = models.CharField(max_length=500, blank=True)
    created_by = models.CharField(max_length=64, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    # 软删除（仅草稿可删）
    is_deleted = models.BooleanField(default=False, db_index=True)
    deleted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=["lc", "end_date"]), models.Index(fields=["is_deleted", "lc"])]


class ContractUnit(models.Model):
    """追加式：扩租=新增行，退租=回填退租日，不改写不删除。"""
    contract = models.ForeignKey(Contract, on_delete=models.CASCADE, related_name="units")
    unit = models.ForeignKey(Unit, on_delete=models.PROTECT)  # PROTECT：历史关联保留
    rent_area = models.DecimalField(**M)
    is_primary = models.BooleanField(default=False)
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    split_from = models.CharField(max_length=32, blank=True)

    class Meta:
        unique_together = [("contract", "unit")]


class Change(models.Model):
    no = models.CharField(max_length=20, unique=True)  # CH-YYYY-NNN
    contract = models.ForeignKey(Contract, on_delete=models.PROTECT, related_name="changes")
    type = models.CharField(max_length=4)
    status = models.CharField(max_length=10, default="draft")
    before_after = models.JSONField(default=dict)
    effective_at = models.DateField(null=True, blank=True)
    approved_by = models.CharField(max_length=64, blank=True)
    doc_ref = models.CharField(max_length=40, blank=True)  # 无补充协议编号不得生效
    note = models.CharField(max_length=300, blank=True)
    created_by = models.CharField(max_length=64, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class Receivable(models.Model):
    bill_no = models.CharField(max_length=24, unique=True)  # BL-YYYYMM-NNNN
    contract = models.ForeignKey(Contract, on_delete=models.PROTECT, related_name="receivables")
    seq = models.PositiveSmallIntegerField(default=1)
    period_from = models.DateField()
    period_to = models.DateField()
    due_date = models.DateField()
    grace_days = models.PositiveSmallIntegerField(default=0)
    cat = models.CharField(max_length=8, default="房租")
    amount = models.DecimalField(**M)
    received = models.DecimalField(default=0, **M)
    tax_point = models.DecimalField(max_digits=5, decimal_places=4, default=0)
    account_tail = models.CharField(max_length=4, blank=True)
    entity_name = models.CharField(max_length=128, blank=True)  # 出账时合作主体名称快照
    entity_credit_code = models.CharField(max_length=18, blank=True)  # 出账时统一社会信用代码快照
    source_bill = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL,
                                    related_name="tax_bills", help_text="税金账单对应的房租账单")
    paid_date = models.DateField(null=True, blank=True)
    invoice_no = models.CharField(max_length=32, blank=True)
    void = models.BooleanField(default=False)  # 作废不删

    class Meta:
        indexes = [models.Index(fields=["contract", "due_date"])]

    @property
    def outstanding(self):
        return self.amount - self.received


class Receipt(models.Model):
    """核销流水：只增不改；更正走红冲（负数记录），不物理删除。"""
    receivable = models.ForeignKey(Receivable, on_delete=models.PROTECT, related_name="receipts")
    amount = models.DecimalField(**M)
    paid_date = models.DateField()
    method = models.CharField(max_length=8, default="银行转账")
    voucher_no = models.CharField(max_length=40, blank=True)
    remark = models.CharField(max_length=300, blank=True)
    operator = models.CharField(max_length=64, blank=True)
    reverses = models.OneToOneField("self", null=True, blank=True, on_delete=models.PROTECT, related_name="reversal")  # 红冲：指向被冲销的原记录，一笔只能冲一次
    reason = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class Commission(models.Model):
    settle_no = models.CharField(max_length=24, unique=True)
    payable_no = models.CharField(max_length=24, unique=True, null=True, blank=True)  # 应付编号：独立于计提单号，PY-YYYYMM-XXXX
    agent = models.ForeignKey(Agent, null=True, on_delete=models.PROTECT)
    contract = models.ForeignKey(Contract, on_delete=models.PROTECT, related_name="commissions")
    fee_type = models.CharField(max_length=8)  # 中介费 / 招商服务费
    basis_type = models.CharField(max_length=8)
    basis = models.DecimalField(max_digits=14, decimal_places=4)
    months = models.DecimalField(max_digits=4, decimal_places=2, null=True, blank=True)
    days = models.PositiveSmallIntegerField(null=True, blank=True)
    rate = models.DecimalField(max_digits=6, decimal_places=4, null=True, blank=True)
    amount = models.DecimalField(**M)  # 冲回为负数红字单
    paid = models.DecimalField(default=0, **M)
    status = models.CharField(max_length=6, default="待确认")  # 待确认 / 待结算 / 部分 / 结清 / 作废
    first_sign = models.BooleanField(default=True)
    reverse_ref = models.CharField(max_length=24, blank=True)
    settle_date = models.DateField(null=True, blank=True)
    voucher = models.CharField(max_length=40, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, null=True, blank=True)  # 应付台账的计提日期；历史单可空
    # 金额纠错闭环（状态不变，仍为「待确认」）：招商反馈金额错误 → 财务更正金额；均只记最后一次并留审计
    amount_original = models.DecimalField(**M, null=True, blank=True)  # 计提原始金额；首次更正时留存
    dispute_reason = models.CharField(max_length=300, blank=True)  # 招商反馈的金额异议原因
    dispute_by = models.CharField(max_length=64, blank=True)  # 反馈操作人
    dispute_at = models.DateTimeField(null=True, blank=True)
    amend_reason = models.CharField(max_length=300, blank=True)  # 财务更正原因
    amend_by = models.CharField(max_length=64, blank=True)  # 更正操作人
    amend_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = [("contract", "fee_type", "reverse_ref")]  # 一单一费，防重复


class CommissionPayment(models.Model):
    """佣金核销流水：只增不改；更正走红冲（负数记录），不物理删除。"""
    commission = models.ForeignKey(Commission, on_delete=models.PROTECT, related_name="payments")
    amount = models.DecimalField(**M)
    paid_date = models.DateField()
    voucher_no = models.CharField(max_length=40, blank=True)
    remark = models.CharField(max_length=300, blank=True)
    operator = models.CharField(max_length=64, blank=True)
    reverses = models.OneToOneField("self", null=True, blank=True, on_delete=models.PROTECT, related_name="reversal")
    created_at = models.DateTimeField(auto_now_add=True)


class DepositRefund(models.Model):
    """押金退款单：退租结算自动生成，独立于佣金计提，不参与三级单价重算。

    应退（balance>0）生成正数退款单进入应付台账；应补缴（balance<0）走应收补缴单。
    """
    refund_no = models.CharField(max_length=24, unique=True)  # 退款单号 TK-YYYY-NNN
    payable_no = models.CharField(max_length=24, unique=True, null=True, blank=True)  # 应付编号 PY-YYYYMM-XXXX，与佣金共用序列
    exit = models.OneToOneField("Exit", null=True, blank=True, on_delete=models.PROTECT, related_name="deposit_refund")
    contract = models.ForeignKey(Contract, on_delete=models.PROTECT, related_name="deposit_refunds")
    tenant_name = models.CharField(max_length=64, blank=True)  # 收款人（承租人）快照
    amount = models.DecimalField(**M)  # 应退金额，>0
    paid = models.DecimalField(default=0, **M)
    status = models.CharField(max_length=8, default="待核销")  # 待核销 / 部分核销 / 已核销
    apply_date = models.DateField(null=True, blank=True)  # 结算依据日（验收日）
    refund_due_date = models.DateField(null=True, blank=True)  # 退还截止日
    settle_date = models.DateField(null=True, blank=True)  # 实际付款日
    voucher = models.CharField(max_length=40, blank=True)
    calc = models.JSONField(default=dict)  # 结算明细快照：押金/扣项/余额
    created_at = models.DateTimeField(auto_now_add=True, null=True, blank=True)


class DepositRefundPayment(models.Model):
    """押金退款付款流水：只增不改；更正走红冲（等额负数）。"""
    refund = models.ForeignKey(DepositRefund, on_delete=models.PROTECT, related_name="payments")
    amount = models.DecimalField(**M)
    paid_date = models.DateField()
    voucher_no = models.CharField(max_length=40, blank=True)
    remark = models.CharField(max_length=300, blank=True)
    operator = models.CharField(max_length=64, blank=True)
    reverses = models.OneToOneField("self", null=True, blank=True, on_delete=models.PROTECT, related_name="reversal")
    created_at = models.DateTimeField(auto_now_add=True)


class Exit(models.Model):
    no = models.CharField(max_length=20, unique=True)  # TZ-YYYY-NNN
    contract = models.ForeignKey(Contract, on_delete=models.PROTECT, related_name="exits")
    reason = models.CharField(max_length=8)  # expiry / early / breach
    status = models.CharField(max_length=8, default="active")  # active / done / cancel
    step = models.PositiveSmallIntegerField(default=1)
    done_steps = models.JSONField(default=list)
    prev_lc = models.CharField(max_length=14, blank=True)
    apply_date = models.DateField(null=True, blank=True)
    planned_exit_date = models.DateField()
    actual_exit_date = models.DateField(null=True, blank=True)
    acceptance_date = models.DateField(null=True, blank=True)
    settlement = models.JSONField(null=True, blank=True)
    deposit_settled = models.BooleanField(default=False)
    supplement_bill_no = models.CharField(max_length=24, blank=True)  # 应补缴生成的应收账单号，防重复
    legal_stage = models.CharField(max_length=4, blank=True)
    litigation = models.BooleanField(default=False)
    closed_at = models.DateTimeField(null=True, blank=True)


class ReminderRule(models.Model):
    code = models.CharField(max_length=24, unique=True)
    name = models.CharField(max_length=32)
    lead_days = models.JSONField(default=list)
    channels = models.JSONField(default=list)
    roles = models.JSONField(default=list)
    enabled = models.BooleanField(default=True)


class Reminder(models.Model):
    rule_code = models.CharField(max_length=24)
    category = models.CharField(max_length=8)
    ref_type = models.CharField(max_length=16)
    ref_id = models.CharField(max_length=32)
    fire_date = models.DateField()
    title = models.CharField(max_length=200)
    read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [("rule_code", "ref_type", "ref_id", "fire_date")]  # 已读/已发不重复


class Document(models.Model):
    """元数据在 MySQL，文件本体在 MongoDB；签署版唯一，以 SHA-256 留证。"""
    doc_id = models.CharField(max_length=32, unique=True)
    contract = models.ForeignKey(Contract, on_delete=models.PROTECT, related_name="documents")
    name = models.CharField(max_length=200)
    doc_type = models.CharField(max_length=8)
    mime = models.CharField(max_length=64)
    size = models.PositiveIntegerField()
    version = models.PositiveSmallIntegerField(default=1)
    signed_flag = models.BooleanField(default=False)
    file_hash = models.CharField(max_length=64)
    mongo_ref = models.CharField(max_length=40)
    # 云端存储路径（WorkBuddy Storage）：非空时文件本体在云端，mongo_ref 记为 "cloud"。
    cloud_path = models.TextField(blank=True, default="")
    keep_years = models.PositiveSmallIntegerField(default=10)  # ≥5，到期只封存不删除
    upload_by = models.CharField(max_length=64, blank=True)
    upload_at = models.DateTimeField(auto_now_add=True)


class ImportBatch(models.Model):
    """存量导入批次：上传 → 字段映射 → 校验预览 → 执行（错误行阻断，整批原子入库）。"""
    import_id = models.CharField(max_length=24, unique=True)  # IMP-YYYYMMDD-NNN
    source = models.CharField(max_length=16)  # contract_catalog / ledger
    filename = models.CharField(max_length=200)
    status = models.CharField(max_length=10, default="uploaded")  # uploaded / mapped / validated / executed
    headers = models.JSONField(default=list)
    rows = models.JSONField(default=list)  # 解析后的原始行（字符串），执行前可反复校验
    total_rows = models.PositiveIntegerField(default=0)  # 行数单独存：列表页不必加载整批 rows
    mapping = models.JSONField(default=dict)  # 表头 → 目标字段
    report = models.JSONField(default=dict)  # {errors, warnings, valid, total}
    result = models.JSONField(default=dict)  # 执行结果与三总数
    created_by = models.CharField(max_length=64, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    executed_at = models.DateTimeField(null=True, blank=True)


class ContractTemplate(models.Model):
    """合同模板（基础数据）：同一 code 下多个版本，仅一个版本启用。
    文件本体在 docstore（MongoDB / 本地 mongomock），关系库只存元数据、SHA-256 与识别出的占位符。
    """
    code = models.CharField(max_length=32, db_index=True)          # 模板编号，跨版本共享
    name = models.CharField(max_length=128)
    version = models.PositiveIntegerField()                        # 1, 2, 3 ... 自动递增
    file_name = models.CharField(max_length=255)
    mime = models.CharField(max_length=96, blank=True)
    size = models.PositiveIntegerField(default=0)
    file_hash = models.CharField(max_length=64)
    mongo_ref = models.CharField(max_length=40)
    placeholders = models.JSONField(default=list)                  # [{token, table, attribute}] 去重保序
    is_active = models.BooleanField(default=False)                 # 同一 code 下仅一个版本启用
    remark = models.CharField(max_length=200, blank=True)
    created_by = models.CharField(max_length=64, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    is_deleted = models.BooleanField(default=False)

    class Meta:
        unique_together = [("code", "version")]
        ordering = ["code", "-version"]
        verbose_name = "合同模板"
        verbose_name_plural = "合同模板"


class Reconciliation(models.Model):
    """月度对账：系统口径与源表逐分核对；差异逐项确认后签认。"""
    month = models.CharField(max_length=7)  # YYYY-MM
    basis = models.CharField(max_length=10)  # receivable（应收，按应付日）/ received（已收，按核销日）
    system_total = models.DecimalField(max_digits=16, decimal_places=2)
    source_total = models.DecimalField(max_digits=16, decimal_places=2)
    diff = models.DecimalField(max_digits=16, decimal_places=2)
    items = models.JSONField(default=list)  # [{tenant, system, source, diff, status, note}]
    status = models.CharField(max_length=6, default="待确认")  # 待确认 / 已签认
    created_by = models.CharField(max_length=64, blank=True)
    signed_by = models.CharField(max_length=64, blank=True)
    signed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
