<template>
<section v-pre class="screen" id="sc-commission">
  <div class="browser">
    <div class="chrome"><span class="dot" style="background:#f16a6a"></span><span class="dot" style="background:#f5c542"></span><span class="dot" style="background:#5ec269"></span><span class="urlbar">http://nas.local:8080/commission</span></div>
    <div class="app">
      <aside class="side">
        <div class="logo">租赁管理系统</div>
        <div class="nav"><span class="ic"></span>概览</div>
        <div class="nav"><span class="ic"></span>合同</div>
        <div class="nav"><span class="ic"></span>房源</div>
        <div class="nav"><span class="ic"></span>客户</div>
        <div class="nav"><span class="ic"></span>收款台账</div>
        <div class="nav"><span class="ic"></span>中介</div><div class="nav on"><span class="ic"></span>佣金</div>
        <div class="nav"><span class="ic"></span>退租</div>
        <div class="nav"><span class="ic"></span>提醒</div>
        <div class="nav"><span class="ic"></span>系统管理</div>
        <div class="me"><span class="av">财</span>张财务 · 财务</div>
      </aside>
      <div class="main">
        <div class="pagehead">
          <div><h1>佣金计提 · 合同 202X-088（新签）</h1><div class="sub">渠道：XX代理 <span class="mono">A-023</span>（中介 · 保护期 6 个月 · 季结）· 计提日 2026-10-20 ｜ 一单一费、独立出单、不与租金账单混编</div></div>
          <div class="acts"><button class="btn btn-p">批量确认计提</button></div>
        </div>
        <div class="grid2">
          <div class="card">
            <div style="display:flex;align-items:center;gap:8px;margin-bottom:10px">
              <span class="badge b-info" style="font-size:12.5px;padding:3px 10px">中介费</span>
              <span style="font-size:11.5px;color:#8a96ad">月租金 × 月数（仅首签）</span>
            </div>
            <div class="dl">
              <span class="dt">收款渠道</span><span class="dv mono">XX代理 A-023（中介）</span><span class="badge b-info">保护期 6 个月</span>
              <span class="dt">计费规则</span><span class="dv mono">首签 = 月租金 × 1.5 个月</span><span></span>
              <span class="dt">基数（月租金）</span><span class="dv mono">¥38,020.83</span><span></span>
              <span class="dt">月数</span><span class="dv mono">1.5</span><span></span>
            </div>
            <div style="border-top:1px dashed var(--line);margin:10px 0"></div>
            <div style="display:flex;justify-content:space-between;align-items:center">
              <span style="font-size:12px;color:#5b6673">计提金额</span><span class="mono" style="font-size:18px;font-weight:700;color:var(--brand-dk)">¥57,031.25</span>
            </div>
            <div style="margin:8px 0"><span class="badge b-ok">首签判定：无前序合同 ✓</span></div>
            <div style="font-size:11.5px;color:#8a96ad;line-height:1.9">
              支付节点：签约 + 首期款到账后 10 个工作日付 90%；开业满 6 个月付 10%<br>
              续约规则：= 首次的 50%；距上份合同结束 ＞90 天 → 提示人工确认<br>
              退租冲回：按未履约月数比例，可在后续应付佣金中抵扣（追索期 12 个月）
            </div>
          </div>
          <div class="card">
            <div style="display:flex;align-items:center;gap:8px;margin-bottom:10px">
              <span class="badge b-info" style="font-size:12.5px;padding:3px 10px">招商服务费</span>
              <span style="font-size:11.5px;color:#8a96ad">单价 × 面积 × 天数</span>
            </div>
            <div class="dl">
              <span class="dt">收款渠道</span><span class="dv mono">XX代理 A-023（中介）</span><span class="badge b-info">季结</span>
              <span class="dt">公式</span><span class="dv mono">单日签约租金 × 面积 × 天数</span><span></span>
              <span class="dt">单日签约租金</span><span class="dv mono">¥2.28（已摊薄免租）</span><span></span>
              <span class="dt">签约面积</span><span class="dv mono">500 ㎡</span><span></span>
              <span class="dt">天数档位</span><span class="dv mono">45 天（中枢）</span><span></span>
            </div>
            <div style="border-top:1px dashed var(--line);margin:10px 0"></div>
            <div style="display:flex;justify-content:space-between;align-items:center">
              <span style="font-size:12px;color:#5b6673">计提金额</span><span class="mono" style="font-size:18px;font-weight:700;color:var(--brand-dk)">¥51,300.00</span>
            </div>
            <div style="margin:8px 0"><span class="badge b-ok">与中介费可并存，分别对应不同服务内容</span></div>
            <div style="font-size:11.5px;color:#8a96ad;line-height:1.9">
              天数区间：30 天下限 / 45–60 中枢 / 90 天政府园区上限<br>
              校验：同一合同命中多个计费方案 → 阻断并人工指定<br>
              口径：应计 / 已付双口径可导出
            </div>
          </div>
        </div>
        <div class="card t" style="margin-top:14px">
          <table class="tb">
            <thead><tr><th>合同</th><th>渠道 / 中介</th><th>费种</th><th>基数</th><th class="num">金额</th><th>状态</th><th>操作</th></tr></thead>
            <tbody>
              <tr><td class="mono">202X-088</td><td>XX代理 <span class="mono" style="color:#8a96ad">A-023</span></td><td>中介费</td><td class="mono">月租金 × 1.5</td><td class="num">¥57,031.25</td><td><span class="badge b-warn">待确认</span></td><td class="lnk">确认</td></tr>
              <tr><td class="mono">202X-088</td><td>XX代理 <span class="mono" style="color:#8a96ad">A-023</span></td><td>招商服务费</td><td class="mono">2.28 × 500 × 45</td><td class="num">¥51,300.00</td><td><span class="badge b-warn">待确认</span></td><td class="lnk">确认</td></tr>
              <tr><td class="mono">202X-085</td><td>中介B <span class="mono" style="color:#8a96ad">A-011</span></td><td>中介费</td><td class="mono">月租金 × 2</td><td class="num">¥62,400.00</td><td><span class="badge b-bad">待确认</span></td><td class="lnk">确认</td></tr>
              <tr><td class="mono">202X-081</td><td>直客 <span class="mono" style="color:#8a96ad">—</span></td><td>招商服务费</td><td class="mono">2.05 × 300 × 45</td><td class="num">¥27,675.00</td><td><span class="badge b-ok">已确认</span></td><td class="lnk">结算</td></tr>
            </tbody>
          </table>
          <div style="padding:10px 14px;border-top:1px solid var(--line);font-size:11.5px;color:#8a96ad">按渠道筛选可看每个中介的应计 / 已付双口径；直客单 agent_id 留空；计提后必须<b>人工确认</b>才入结算台账。</div>
        </div>
        <div class="hint">首签 / 续约由 <span class="mono">tenant.first_sign_date</span> 与合同链自动判定；距上份合同结束 ＞90 天须人工确认（首签 / 续约二选一）并留痕；退租发起时按未履约月数生成冲回单（红字），原单留痕不删除；同一合同命中多个计费方案 → 阻断并人工指定。</div>
      </div>
    </div>
  </div>
  <p class="cap"><b>交互说明：</b>双卡自动计算 + 首签判定徽标，每张卡与明细行均标明<b>收款渠道 / 中介</b>（名称 + agent_id + 保护期 / 结算周期）；「距上份 &gt; 90 天」弹出人工确认框（按首签 / 按续约二选一并留痕）；计提明细支持按渠道筛选与批量确认；结算登记已付后更新 paid / outstanding 双口径；冲回入口在退租单完结时自动提示。</p>
</section>
</template>
