// Module 1: Bảng Phân Công Vị Trí Làm Việc & Lịch Trực
let currentWeekStartDate = null;
let scheduleStaffList = [];
let schedulePositions = [];
let scheduleData = null;
let currentScheduleView = 'week'; // 'week' or 'day'

window.loadScheduleModule = async function() {
  if (!currentWeekStartDate) {
    const today = new Date();
    // Monday of current week
    const day = today.getDay();
    const diff = today.getDate() - day + (day === 0 ? -6 : 1);
    const monday = new Date(today.setDate(diff));
    currentWeekStartDate = formatDateToISO(monday);
  }

  await loadStaffAndPositions();
  await fetchWeeklySchedule();
  await loadShiftHandovers();
};

function formatDateToISO(d) {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${y}-${m}-${day}`;
}

async function loadStaffAndPositions() {
  try {
    const [resUsers, resPos] = await Promise.all([
      fetch('/api/schedule/users'),
      fetch('/api/schedule/positions')
    ]);
    const dataUsers = await resUsers.json();
    const dataPos = await resPos.json();

    scheduleStaffList = dataUsers.users || [];
    schedulePositions = dataPos.positions || [];
  } catch (err) {
    console.error('Error loading positions or staff', err);
  }
}

async function fetchWeeklySchedule() {
  const container = document.getElementById('schedule-table-container');
  if (!container) return;

  container.innerHTML = '<div class="p-12 text-center text-slate-500"><div class="animate-spin inline-block w-8 h-8 border-4 border-sky-600 border-t-transparent rounded-full mb-3"></div><div>Đang tải lịch phân công vị trí...</div></div>';

  try {
    const res = await fetch(`/api/schedule/weekly?start_date=${currentWeekStartDate}`);
    const data = await res.json();
    if (!res.ok || !data.success) {
      container.innerHTML = '<div class="p-8 text-center text-red-500 font-semibold">Không thể tải dữ liệu lịch phân công.</div>';
      return;
    }

    scheduleData = data;
    renderWeeklyScheduleGrid(data);
  } catch (err) {
    container.innerHTML = '<div class="p-8 text-center text-red-500 font-semibold">Lỗi kết nối máy chủ khi tải lịch.</div>';
  }
}

function renderWeeklyScheduleGrid(data) {
  const container = document.getElementById('schedule-table-container');
  const isAdmin = currentUser && ['truong_khoa', 'ktv_truong'].includes(currentUser.role);
  const myId = currentUser ? currentUser.id : null;

  // Format header dates
  const weekDates = data.week_dates; // Array of 7 'YYYY-MM-DD'
  const dayLabels = ['Thứ Hai', 'Thứ Ba', 'Thứ Tư', 'Thứ Năm', 'Thứ Sáu', 'Thứ Bảy', 'Chủ Nhật'];

  // Update date range banner
  const rangeBanner = document.getElementById('schedule-date-range-text');
  if (rangeBanner) {
    const dStart = new Date(weekDates[0]);
    const dEnd = new Date(weekDates[6]);
    rangeBanner.textContent = `Tuần từ ${dStart.toLocaleDateString('vi-VN')} đến ${dEnd.toLocaleDateString('vi-VN')}`;
  }

  // Categories mapping
  const catNames = {
    'blood': { name: '1. VỊ TRÍ LẤY MÁU NGOẠI TRÚ & NỘI TRÚ (2 PHÒNG LẤY MÁU)', color: 'bg-rose-50 text-rose-900 border-rose-200' },
    'machine': { name: '2. VẬN HÀNH PHÒNG MÁY XÉT NGHIỆM (HUYẾT HỌC, SINH HÓA, ĐÔNG MÁU...)', color: 'bg-blue-50 text-blue-900 border-blue-200' },
    'warehouse': { name: '3. QUẢN LÝ KHO HÓA CHẤT & VẬT TƯ TIÊU HAO', color: 'bg-amber-50 text-amber-900 border-amber-200' },
    'quality_2429': { name: '4. QUẢN LÝ SỔ SÁCH & HỒ SƠ CHẤT LƯỢNG (QĐ 2429)', color: 'bg-teal-50 text-teal-900 border-teal-200' },
    'direct': { name: '5. THƯỜNG TRỰC CẤP CỨU & TRỰC ĐÊM 24/24', color: 'bg-purple-50 text-purple-900 border-purple-200' }
  };

  let html = `
    <div class="overflow-x-auto rounded-xl border border-slate-200 shadow-sm bg-white">
      <table class="w-full text-xs text-left border-collapse">
        <thead>
          <tr class="bg-sky-800 text-white font-bold text-center">
            <th class="p-3 border border-sky-700 min-w-[200px] text-left">VỊ TRÍ CÔNG TÁC</th>
            <th class="p-3 border border-sky-700 w-16">CA</th>
  `;

  const approvedLeaves = data.approved_leaves || [];

  weekDates.forEach((dStr, idx) => {
    const parts = dStr.split('-');
    const shortDate = `${parts[2]}/${parts[1]}`;
    // Check if this date is today
    const isToday = dStr === formatDateToISO(new Date());
    const todayBadge = isToday ? '<span class="ml-1 px-1.5 py-0.5 bg-amber-400 text-amber-950 rounded text-[10px] font-extrabold uppercase">Hôm nay</span>' : '';
    const dayLeaves = approvedLeaves.filter(l => l.leave_date === dStr);
    const leaveNames = Array.from(new Set(dayLeaves.map(l => l.full_name.replace('CN. ', ''))));
    const leaveHeaderHtml = leaveNames.length > 0
      ? `<div class="mt-1 px-1.5 py-0.5 rounded bg-rose-500/90 text-white text-[10px] font-bold truncate" title="Nhân sự nghỉ phép: ${leaveNames.join(', ')}">🏖️ Nghỉ: ${leaveNames.join(', ')}</div>`
      : '';

    html += `
      <th class="p-2.5 border border-sky-700 min-w-[140px] ${isToday ? 'bg-sky-900 ring-2 ring-amber-400' : ''}">
        <div class="text-xs uppercase font-extrabold">${dayLabels[idx]} ${todayBadge}</div>
        <div class="text-[11px] font-normal text-sky-200">${shortDate}</div>
        ${leaveHeaderHtml}
      </th>
    `;
  });

  html += `
          </tr>
        </thead>
        <tbody class="divide-y divide-slate-200">
  `;

  let currentCategory = null;

  schedulePositions.forEach(pos => {
    // If new category, render section banner
    if (pos.category !== currentCategory) {
      currentCategory = pos.category;
      const catInfo = catNames[currentCategory] || { name: currentCategory.toUpperCase(), color: 'bg-slate-100 text-slate-800 border-slate-200' };
      html += `
        <tr class="${catInfo.color} font-bold text-xs">
          <td colspan="9" class="py-2 px-3 border border-slate-300">
            <div class="flex items-center gap-2">
              <span class="w-2.5 h-2.5 rounded-full bg-current opacity-70"></span>
              <span>${catInfo.name}</span>
            </div>
          </td>
        </tr>
      `;
    }

    // Warehouse and Quality 2429 are rendered as merged whole-day responsibility rows
    if (pos.category === 'warehouse' || pos.category === 'quality_2429') {
      html += `
        <tr class="hover:bg-slate-50/70 transition">
          <td class="p-3 border border-slate-200 align-middle bg-white font-medium text-slate-800">
            <div class="font-bold text-slate-900">${pos.name}</div>
          </td>
          <td class="p-2 border border-slate-200 text-center font-bold bg-slate-50/50 text-teal-700">
            Cả ngày
          </td>
          <td colspan="7" class="p-3 border border-slate-200 bg-slate-50/40 text-slate-700 text-xs font-medium leading-relaxed">
            ${pos.description || ''}
          </td>
        </tr>
      `;
      return;
    }

    // Determine shifts to show for this position
    let shifts = ['sang', 'chieu'];
    if (pos.category === 'direct') {
      shifts = ['truc'];
    } else if (['BLOOD_THUONG_2', 'BLOOD_VIP', 'MACH_1', 'MACH_2'].includes(pos.code)) {
      shifts = ['sang'];
    } else if (pos.code === 'MACH_SIGN_PM') {
      shifts = ['chieu'];
    }

    shifts.forEach((shift, sIdx) => {
      let shiftName = shift === 'sang' ? 'Sáng<br><span class="text-[10px] font-normal text-slate-500">(7h00-11h00)</span>' : (shift === 'chieu' ? 'Chiều<br><span class="text-[10px] font-normal text-slate-500">(13h00-17h00)</span>' : '24/24h');
      if (pos.code === 'BLOOD_VIP') {
        shiftName = 'Nguyên ngày<br><span class="text-[10px] font-normal text-slate-500">(7h00-15h00)</span>';
      }
      const shiftColor = shift === 'sang' ? 'text-sky-700 font-semibold' : (shift === 'chieu' ? 'text-amber-700 font-semibold' : 'text-purple-700 font-bold');

      html += `<tr class="hover:bg-slate-50/70 transition">`;

      if (sIdx === 0) {
        html += `
          <td rowspan="${shifts.length}" class="p-3 border border-slate-200 align-top bg-white font-medium text-slate-800">
            <div class="font-bold text-slate-900">${pos.name}</div>
            <div class="text-[11px] text-slate-500 mt-0.5 leading-snug">${pos.description || ''}</div>
          </td>
        `;
      }

      html += `
        <td class="p-2 border border-slate-200 text-center font-bold bg-slate-50/50 ${shiftColor}">
          ${shiftName}
        </td>
      `;

      // 7 days cells
      weekDates.forEach(dStr => {
        const key = `${pos.id}_${dStr}_${shift}`;
        const assignment = data.schedule_map[key];
        const isMyCell = assignment && assignment.user_id === myId;
        const cellClass = isMyCell ? 'user-highlight-shift' : '';

        html += `
          <td class="p-1.5 border border-slate-200 text-center align-middle ${cellClass}">
        `;

        if (isAdmin) {
          // Check if assigned user is on approved leave on this date & shift
          const isAssignedOnLeave = assignment && approvedLeaves.some(l =>
            l.user_id === assignment.user_id &&
            l.leave_date === dStr &&
            (l.shift === 'all' || l.shift === shift || shift === 'truc')
          );

          // Admin can change selection directly
          html += `
            <select onchange="handleScheduleChange('${dStr}', '${shift}', ${pos.id}, this.value)"
                    class="w-full text-xs font-semibold py-1 px-1.5 rounded border ${isAssignedOnLeave ? 'border-red-500 bg-red-50 text-red-900' : 'border-slate-300 bg-white'} focus:ring-1 focus:ring-sky-500 cursor-pointer ${isMyCell ? 'font-bold text-sky-800 bg-sky-50 border-sky-400' : 'text-slate-700'}">
              <option value="0">-- Trống --</option>
          `;
          scheduleStaffList.forEach(u => {
            const selected = (assignment && assignment.user_id === u.id) ? 'selected' : '';
            const userOnLeave = approvedLeaves.some(l =>
              l.user_id === u.id &&
              l.leave_date === dStr &&
              (l.shift === 'all' || l.shift === shift || shift === 'truc')
            );
            const leaveSuffix = userOnLeave ? ' ⚠️ (Đang nghỉ)' : '';
            html += `<option value="${u.id}" ${selected}>${u.full_name}${leaveSuffix}</option>`;
          });
          html += `</select>`;
          if (isAssignedOnLeave) {
            html += `<div class="mt-0.5 text-[10px] font-bold text-red-600 leading-tight">⚠️ Trùng lịch nghỉ!</div>`;
          }
          if (assignment && assignment.note) {
            html += `<div class="mt-0.5 text-[10px] italic text-slate-500 leading-tight">(${assignment.note})</div>`;
          }
        } else {
          // Regular view
          if (assignment) {
            const noteHtml = assignment.note ? `<div class="mt-0.5 text-[10px] italic text-slate-500 leading-tight">(${assignment.note})</div>` : '';
            if (isMyCell) {
              html += `
                <div class="py-1 px-1.5 bg-sky-600 text-white rounded font-bold text-xs shadow-sm flex items-center justify-center gap-1">
                  <span>★</span>
                  <span>${assignment.full_name}</span>
                </div>
                ${noteHtml}
              `;
            } else {
              html += `
                <div class="py-1 px-1.5 bg-slate-100 text-slate-800 rounded font-medium text-xs truncate" title="${assignment.full_name}">
                  ${assignment.full_name}
                </div>
                ${noteHtml}
              `;
            }
          } else {
            html += `<span class="text-slate-300 text-[11px] italic">--</span>`;
          }
        }

        html += `</td>`;
      });

      html += `</tr>`;
    });
  });

  html += `
        </tbody>
      </table>
    </div>
  `;

  container.innerHTML = html;
}

async function handleScheduleChange(work_date, shift, position_id, user_id) {
  try {
    const res = await fetch('/api/schedule/assign', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        work_date,
        shift,
        position_id,
        user_id: parseInt(user_id) || 0
      })
    });
    const data = await res.json();
    if (res.ok && data.success) {
      showToast('Cập nhật phân công thành công!', 'success');
      loadKPIStats();
    } else {
      showToast(data.detail || 'Không thể lưu phân công.', 'error');
    }
  } catch (err) {
    showToast('Lỗi kết nối khi cập nhật lịch.', 'error');
  }
}

function prevWeek() {
  const d = new Date(currentWeekStartDate);
  d.setDate(d.getDate() - 7);
  currentWeekStartDate = formatDateToISO(d);
  fetchWeeklySchedule();
}

function nextWeek() {
  const d = new Date(currentWeekStartDate);
  d.setDate(d.getDate() + 7);
  currentWeekStartDate = formatDateToISO(d);
  fetchWeeklySchedule();
}

function currentWeek() {
  const today = new Date();
  const day = today.getDay();
  const diff = today.getDate() - day + (day === 0 ? -6 : 1);
  const monday = new Date(today.setDate(diff));
  currentWeekStartDate = formatDateToISO(monday);
  fetchWeeklySchedule();
}

function exportScheduleToExcel() {
  window.open(`/api/schedule/export-excel?start_date=${currentWeekStartDate}`, '_blank');
}

function printWeeklySchedule() {
  window.print();
}

async function copyWeekToNext() {
  const curMonday = new Date(currentWeekStartDate);
  const nextMonday = new Date(curMonday);
  nextMonday.setDate(nextMonday.getDate() + 7);
  const nextMondayStr = formatDateToISO(nextMonday);

  if (!confirm(`Bạn có chắc chắn muốn sao chép toàn bộ lịch phân công của tuần này sang tuần sau (bắt đầu từ ${nextMondayStr})?`)) return;

  try {
    const res = await fetch(`/api/schedule/copy-week?from_start_date=${currentWeekStartDate}&to_start_date=${nextMondayStr}`, {
      method: 'POST'
    });
    const data = await res.json();
    if (res.ok && data.success) {
      showToast(data.message, 'success');
      // Jump to next week
      currentWeekStartDate = nextMondayStr;
      fetchWeeklySchedule();
    } else {
      showToast(data.detail || 'Không thể sao chép lịch.', 'error');
    }
  } catch (err) {
    showToast('Lỗi kết nối khi sao chép lịch.', 'error');
  }
}

// ================= SHIFT HANDOVERS (AI TRỰC RA - AI TRỰC VÀO) =================
window.loadShiftHandovers = async function() {
  const dateInput = document.getElementById('ho-date');
  if (dateInput && !dateInput.value) {
    dateInput.value = formatDateToISO(new Date());
  }

  const outSelect = document.getElementById('ho-outgoing-user');
  const inSelect = document.getElementById('ho-incoming-user');
  if (outSelect && inSelect && scheduleStaffList.length > 0) {
    const optsHtml = scheduleStaffList.map(u => `<option value="${u.id}">${u.full_name}</option>`).join('');
    outSelect.innerHTML = `<option value="">-- Chọn KTV ra trực --</option>` + optsHtml;
    inSelect.innerHTML = `<option value="">-- Chọn KTV vào trực --</option>` + optsHtml;
  }

  try {
    const res = await fetch('/api/schedule/handovers');
    const data = await res.json();
    if (!res.ok || !data.success) return;

    const handovers = data.handovers || [];
    const summaryEl = document.getElementById('handover-today-summary');

    // Auto pre-select suggested outgoing / incoming
    if (outSelect && !outSelect.value && data.suggested_outgoing) {
      outSelect.value = String(data.suggested_outgoing.user_id);
    }
    if (inSelect && !inSelect.value && data.suggested_incoming) {
      inSelect.value = String(data.suggested_incoming.user_id);
    }

    if (summaryEl) {
      const latest = handovers[0];
      if (latest) {
        summaryEl.innerHTML = `Gần nhất (${latest.handover_date}): <span class="text-rose-200 font-bold">Ra: ${latest.outgoing_name}</span> ➔ <span class="text-emerald-200 font-bold">Vào: ${latest.incoming_name}</span>`;
      } else if (data.suggested_outgoing || data.suggested_incoming) {
        const outN = data.suggested_outgoing ? data.suggested_outgoing.full_name : 'Chưa xếp';
        const inN = data.suggested_incoming ? data.suggested_incoming.full_name : 'Chưa xếp';
        summaryEl.innerHTML = `Theo lịch trực: <span class="text-rose-200 font-bold">Ra: ${outN}</span> ➔ <span class="text-emerald-200 font-bold">Vào: ${inN}</span>`;
      } else {
        summaryEl.textContent = 'Chưa có lượt bàn giao trực nào';
      }
    }

    const tbody = document.getElementById('shift-handovers-tbody');
    if (!tbody) return;

    if (handovers.length === 0) {
      tbody.innerHTML = `
        <tr>
          <td colspan="7" class="p-6 text-center text-slate-400">
            Chưa có dữ liệu bàn giao ca trực. Chọn KTV Ra Trực &amp; KTV Vào Trực ở trên rồi bấm <b>"✓ Lưu Giao Ca"</b>.
          </td>
        </tr>
      `;
      return;
    }

    const isAdmin = currentUser && ['truong_khoa', 'ktv_truong'].includes(currentUser.role);
    const myId = currentUser ? currentUser.id : null;

    tbody.innerHTML = handovers.map((h, idx) => {
      const parts = (h.handover_date || '').split('-');
      const dVN = parts.length === 3 ? `${parts[2]}/${parts[1]}/${parts[0]}` : h.handover_date;
      const canDel = isAdmin || (myId && h.created_by === myId);
      return `
        <tr class="hover:bg-purple-50/30 transition border-b border-slate-100">
          <td class="p-2.5 text-center font-bold text-slate-400">${idx + 1}</td>
          <td class="p-2.5 text-center font-mono font-bold text-slate-800 whitespace-nowrap">${dVN}</td>
          <td class="p-2.5 font-semibold text-purple-900">${h.shift_time}</td>
          <td class="p-2.5">
            <span class="px-2 py-0.5 rounded-lg bg-rose-50 text-rose-800 border border-rose-200 font-bold whitespace-nowrap">⬅️ ${h.outgoing_name}</span>
          </td>
          <td class="p-2.5">
            <span class="px-2 py-0.5 rounded-lg bg-emerald-50 text-emerald-800 border border-emerald-200 font-bold whitespace-nowrap">➡️ ${h.incoming_name}</span>
          </td>
          <td class="p-2.5 text-slate-700">
            <div><b class="text-slate-800">Máy:</b> ${h.equipment_status || 'Bình thường'}</div>
            <div class="text-[11px] text-slate-500"><b>Mẫu tồn:</b> ${h.pending_samples || 'Không'}${h.notes ? ` • <b>Ghi chú:</b> ${h.notes}` : ''}</div>
          </td>
          <td class="p-2.5 text-center">
            ${canDel ? `<button onclick="deleteShiftHandover(${h.id})" class="px-2 py-1 text-red-600 hover:bg-red-50 rounded border border-red-200 text-[11px] font-bold">Xóa</button>` : '--'}
          </td>
        </tr>
      `;
    }).join('');
  } catch (err) {
    console.error('Error loading shift handovers', err);
  }
};

window.submitShiftHandover = async function() {
  const handover_date = document.getElementById('ho-date')?.value;
  const shift_time = document.getElementById('ho-shift-time')?.value;
  const outEl = document.getElementById('ho-outgoing-user');
  const inEl = document.getElementById('ho-incoming-user');
  const equipment_status = document.getElementById('ho-equipment')?.value?.trim();
  const pending_samples = document.getElementById('ho-samples')?.value?.trim();
  const notes = document.getElementById('ho-notes')?.value?.trim();

  const outgoing_user_id = outEl && outEl.value ? parseInt(outEl.value) : null;
  const incoming_user_id = inEl && inEl.value ? parseInt(inEl.value) : null;
  const outgoing_name = outEl && outEl.selectedIndex > 0 ? outEl.options[outEl.selectedIndex].text : '';
  const incoming_name = inEl && inEl.selectedIndex > 0 ? inEl.options[inEl.selectedIndex].text : '';

  if (!outgoing_name || !incoming_name) {
    showToast('Vui lòng chọn đầy đủ KTV Ra Trực và KTV Vào Trực!', 'warning');
    return;
  }

  try {
    const res = await fetch('/api/schedule/handovers', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        handover_date,
        shift_time,
        outgoing_user_id,
        outgoing_name,
        incoming_user_id,
        incoming_name,
        equipment_status,
        pending_samples,
        notes
      })
    });
    const data = await res.json();
    if (res.ok && data.success) {
      showToast(data.message, 'success');
      if (document.getElementById('ho-notes')) document.getElementById('ho-notes').value = '';
      await loadShiftHandovers();
    } else {
      showToast(data.detail || 'Không thể lưu bàn giao trực.', 'error');
    }
  } catch (err) {
    showToast('Lỗi kết nối khi lưu bàn giao trực.', 'error');
  }
};

window.deleteShiftHandover = async function(id) {
  if (!confirm('Xóa bản ghi bàn giao ca trực này?')) return;
  try {
    const res = await fetch(`/api/schedule/handovers/${id}`, { method: 'DELETE' });
    const data = await res.json();
    if (res.ok && data.success) {
      showToast('Đã xóa bản ghi bàn giao trực.', 'info');
      await loadShiftHandovers();
    } else {
      showToast(data.detail || 'Không thể xóa.', 'error');
    }
  } catch (err) {
    showToast('Lỗi kết nối.', 'error');
  }
};

window.printShiftHandoverForm = function() {
  const dateVal = document.getElementById('ho-date')?.value || '';
  const parts = dateVal.split('-');
  const dStr = parts.length === 3 ? `${parts[2]}/${parts[1]}/${parts[0]}` : '……/……/202…';
  const outEl = document.getElementById('ho-outgoing-user');
  const inEl = document.getElementById('ho-incoming-user');
  const outName = outEl && outEl.selectedIndex > 0 ? outEl.options[outEl.selectedIndex].text : '………………………………';
  const inName = inEl && inEl.selectedIndex > 0 ? inEl.options[inEl.selectedIndex].text : '………………………………';
  const eqNote = document.getElementById('ho-equipment')?.value?.trim() || '';
  const smpNote = document.getElementById('ho-samples')?.value?.trim() || '';
  const extraNote = document.getElementById('ho-notes')?.value?.trim() || '';

  const win = window.open('', '_blank', 'width=960,height=1100');
  if (!win) return;
  win.document.write(`<!DOCTYPE html><html lang="vi"><head><meta charset="UTF-8"><title>Biên bản bàn giao tua trực - ${dStr}</title>
  <style>
    @page { size: A4 portrait; margin: 12mm 14mm 12mm 18mm; }
    body { font-family: "Times New Roman", serif; font-size: 11pt; color: #000; line-height: 1.3; margin: 0; }
    table { width: 100%; border-collapse: collapse; margin-bottom: 6px; font-size: 10pt; }
    th, td { border: 1px solid #16365C; padding: 4px 6px; vertical-align: middle; }
    th { background: #EEF3F8; color: #16365C; font-weight: bold; text-align: center; }
    .no-bdr td { border: none !important; }
    h2 { text-align: center; color: #16365C; font-size: 15pt; margin: 6px 0 8px; text-transform: uppercase; }
    .sec { color: #16365C; font-weight: bold; margin: 8px 0 3px; font-size: 11pt; }
    .sub { color: #1F4E79; font-weight: bold; margin: 5px 0 3px; font-size: 10.5pt; }
    .box { min-height: 36px; border: 1px solid #16365C; padding: 5px 8px; margin-bottom: 5px; }
    .sig td { height: 75px; vertical-align: top; text-align: center; }
    .sig-name { margin-top: 42px; font-weight: bold; }
  </style></head><body>
  <table class="no-bdr"><tr>
    <td style="width:14%;text-align:center;"><img src="/static/assets/logo.png" style="width:52px;height:52px;object-fit:contain;"></td>
    <td style="width:36%;text-align:center;font-size:9.5pt;">
      <div style="color:#16365C;">SỞ Y TẾ TỈNH VĨNH LONG</div>
      <div style="color:#16365C;font-weight:bold;">BỆNH VIỆN ĐA KHOA THIÊN ÂN</div>
      <div style="color:#1F4E79;font-weight:bold;">KHOA XÉT NGHIỆM</div>
    </td>
    <td style="width:50%;text-align:center;font-size:10pt;">
      <div style="color:#16365C;font-weight:bold;">CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM</div>
      <div style="font-weight:bold;text-decoration:underline;">Độc lập – Tự do – Hạnh phúc</div>
    </td>
  </tr></table>
  <h2>BIÊN BẢN BÀN GIAO TUA TRỰC</h2>
  <table>
    <tr><td style="width:50%;">Thời gian bàn giao: …… giờ ……, ngày ${dStr}</td><td>Chế độ trực: ☐ Ca ngày (07h–16h) &nbsp; ☐ Ca đêm (16h–07h)</td></tr>
    <tr><td><b>KTV ra trực (……/……):</b> ${outName}</td><td><b>KTV nhận trực (……/……):</b> ${inName}</td></tr>
  </table>
  <div class="sec">A. BÁO CÁO TRỰC NGÀY ${dStr}</div>
  <div class="sub">1. Báo cáo số liệu chuyên môn:</div>
  <table>
    <tr><th colspan="2">Tổng số XN nội trú</th><th colspan="2">Tổng số XN ngoại trú</th><th>Khám sức khỏe (KSK)</th><th>Tổng số XN gửi</th></tr>
    <tr><td colspan="2" style="text-align:center;">……………… ca</td><td colspan="2" style="text-align:center;">……………… ca</td><td style="text-align:center;">……………… ca</td><td style="text-align:center;">……………… ca</td></tr>
    <tr><td><b>Vi sinh (nuôi cấy)</b></td><td></td><td><b>Sinh hóa</b></td><td></td><td><b>Đông máu</b></td><td></td></tr>
    <tr><td><b>Ký sinh trùng</b></td><td></td><td><b>Huyết học</b></td><td></td><td><b>Khí máu</b></td><td></td></tr>
    <tr><td><b>PCR</b></td><td></td><td><b>Miễn dịch</b></td><td></td><td><b>Tiền sản</b></td><td></td></tr>
  </table>
  <div class="sub">2. Báo cáo mua, sử dụng và tồn kho chế phẩm máu (Tủ trữ máu Haier HXC-106: 2°C – 6°C)</div>
  <div><b>2.1. Bảng kiểm kê số lượng máu tồn kho &amp; lĩnh / mua mới trong tua trực:</b></div>
  <table>
    <tr><th>Chế phẩm máu</th><th>Nhóm A</th><th>Nhóm B</th><th>Nhóm O</th><th>Nhóm AB</th><th>Lĩnh / Mua mới</th><th>Hạn dùng gần nhất / Ghi chú</th></tr>
    <tr><td>Khối hồng cầu lắng (HCL 250 / 350 ml)</td><td></td><td></td><td></td><td></td><td></td><td></td></tr>
    <tr><td>Huyết tương tươi đông lạnh (HTĐL)</td><td></td><td></td><td></td><td></td><td></td><td></td></tr>
    <tr><td>Chế phẩm khác: …………………………</td><td></td><td></td><td></td><td></td><td></td><td></td></tr>
  </table>
  <div><b>2.2. Danh sách người bệnh truyền máu &amp; chế phẩm máu cần lưu ý (Crossmatch / túi máu cận hạn):</b></div>
  <table>
    <tr><th style="width:40px;">STT</th><th>Họ và tên người bệnh</th><th style="width:50px;">Tuổi</th><th>Khoa / Phòng</th><th>Chế phẩm, Nhóm máu &amp; Số lượng</th><th>Mã túi máu / Ghi chú phản ứng</th></tr>
    <tr><td style="text-align:center;">01</td><td></td><td></td><td></td><td></td><td></td></tr>
    <tr><td style="text-align:center;">02</td><td></td><td></td><td></td><td></td><td></td></tr>
    <tr><td style="text-align:center;">03</td><td></td><td></td><td></td><td></td><td></td></tr>
  </table>
  <div class="sec">B. TÌNH TRẠNG THIẾT BỊ, HÓA CHẤT, CA BẤT THƯỜNG VÀ VỆ SINH ATSH CẤP II</div>
  <div class="sub">1. Tình trạng máy móc, thiết bị xét nghiệm, phần mềm LIS và nhiệt độ chuỗi lạnh</div>
  <table>
    <tr><th>Hạng mục kiểm tra</th><th>Đánh giá trạng thái (Đánh dấu ✓)</th><th>Ghi chú lỗi / Nhiệt độ thực tế / Xử lý</th></tr>
    <tr><td>Các máy xét nghiệm (Huyết học, Sinh hóa, Miễn dịch, Ký sinh trùng, Nước tiểu, Đông máu)</td><td>☐ Thiết bị đầy đủ, hoạt động tốt<br>☐ Có thiết bị hư hỏng / báo lỗi</td><td>${eqNote}</td></tr>
    <tr><td>Thiết bị hỗ trợ (Ly tâm, Kính hiển vi, Tủ ATSH Cấp II, Nồi hấp) &amp; Phần mềm LIS LeoHospital V2.0</td><td>☐ Hoạt động ổn định, kết nối tốt<br>☐ Gián đoạn / Lỗi kết nối</td><td></td></tr>
    <tr><td>Nhiệt độ chuỗi lạnh: Tủ HC (2–8°C), Tủ máu (2–6°C), Tủ âm (-20°C), Phòng máy</td><td>☐ Đạt giới hạn cho phép<br>☐ Vượt ngưỡng nhiệt độ</td><td>Tủ HC: ……°C | Tủ máu: ……°C<br>Tủ âm: ……°C | Phòng máy: ……°C</td></tr>
  </table>
  <div class="sub">2. Tình trạng hóa chất, thuốc thử, vật tư tiêu hao và hộp chống sốc phản vệ</div>
  <table>
    <tr><th>Trạng thái hóa chất &amp; vật tư</th><th>Chi tiết hóa chất / vật tư cận mức hoặc thiếu cần bổ sung</th></tr>
    <tr><td>☐ Hóa chất, VTTH &amp; Hộp chống sốc đầy đủ<br>☐ Có hóa chất / vật tư thiếu hoặc cận hạn</td><td>Ghi rõ tên hóa chất / số lô / số lượng cần bổ sung: ${extraNote}</td></tr>
  </table>
  <div class="sub">3. Các ca bất thường, Giá trị nguy kịch (Read-back &lt; 15 phút) và mẫu từ chối cần chú ý</div>
  <table>
    <tr><th style="width:40px;">STT</th><th>Mã BN / SID</th><th>Họ và tên người bệnh</th><th>Khoa / Phòng</th><th>Chỉ số nguy kịch / Bất thường</th><th>Giờ báo BS &amp; Hướng xử lý</th></tr>
    <tr><td style="text-align:center;">01</td><td></td><td></td><td></td><td></td><td></td></tr>
    <tr><td style="text-align:center;">02</td><td></td><td></td><td></td><td></td><td></td></tr>
    <tr><td style="text-align:center;">03</td><td></td><td></td><td></td><td></td><td></td></tr>
  </table>
  <div class="sub">4. Những công việc tồn đọng cần xử lý tiếp và bàn giao vệ sinh An toàn sinh học Cấp II</div>
  <div style="font-size:10pt;margin-bottom:6px;">
    • Mẫu đang chạy dở / Mẫu chuyển gửi PXN tham chiếu (Hòa Hảo / Thiên Ân) chờ kết quả: ${smpNote || '………………………………………………………………'}<br>
    • Vệ sinh cuối ca: ☐ Đã khử khuẩn mặt bàn làm việc &nbsp;&nbsp; ☐ Đã đóng gói &amp; bàn giao chất thải y tế &nbsp;&nbsp; ☐ Đã khóa an toàn kho hóa chất<br>
    • Công việc khác bàn giao ca sau tiếp tục theo dõi: ……………………………………………………………………………………………
  </div>
  <div class="sec">C. NỘI DUNG BÁO CÁO GIAO BAN KHOA VÀ Ý KIẾN CHỈ ĐẠO</div>
  <div style="font-size:10pt;margin-bottom:4px;">• Thời gian họp giao ban khoa: …… giờ ……, ngày ${dStr} &nbsp;|&nbsp; Nhân sự có mặt: ……/…… &nbsp;(Vắng: ……………………)</div>
  <div><b>1. Báo cáo tình hình hoạt động của khoa và triển khai chỉ đạo của Bệnh viện (Giao ban cấp II / ĐD trưởng)</b></div>
  <div class="box"></div>
  <div><b>2. Ý kiến đề xuất của nhân viên và ý kiến của Lãnh đạo khoa</b></div>
  <div class="box"></div>
  <div><b>3. Kết luận của Trưởng khoa / Chủ trì giao ban</b></div>
  <div class="box"></div>
  <div style="font-style:italic;margin:6px 0;">Biên bản bàn giao và giao ban kết thúc vào lúc …… giờ …… cùng ngày, đã thông qua các thành viên thống nhất ký tên.</div>
  <table class="sig">
    <tr><th>KTV RA TRỰC BÀN GIAO</th><th>KTV NHẬN TRỰC TIẾP NHẬN</th><th>XÁC NHẬN GIAO BAN KHOA</th></tr>
    <tr>
      <td><i>(Ký, ghi rõ họ tên)</i><div class="sig-name">${outName}</div></td>
      <td><i>(Ký, ghi rõ họ tên)</i><div class="sig-name">${inName}</div></td>
      <td><b>KTV Trưởng / Trưởng khoa XN</b><div class="sig-name">CN. Nguyễn Trường Duy / CN. Lê Đình Tú</div></td>
    </tr>
  </table>
  <script>window.onload = function(){ window.print(); };</script></body></html>`);
  win.document.close();
};
