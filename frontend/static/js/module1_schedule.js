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
    'blood': { name: '1. VỊ TRÍ LẤY MÁU NGOẠI TRÚ & NỘI TRÚ (DUY & TÚ KHÔNG LẤY MÁU; CÒN 5 NGƯỜI THÌ BỎ LM3)', color: 'bg-rose-50 text-rose-900 border-rose-200' },
    'machine': { name: '2. VẬN HÀNH PHÒNG MÁY (PM1, PM2), QC ĐẦU NGÀY & KÝ DUYỆT KẾT QUẢ', color: 'bg-blue-50 text-blue-900 border-blue-200' },
    'warehouse': { name: '3. QUẢN LÝ KHO HÓA CHẤT & HỒ SƠ CHẤT LƯỢNG (QĐ 2429/QĐ-BYT & ISO 15189:2022)', color: 'bg-amber-50 text-amber-900 border-amber-200' },
    'direct': { name: '4. THƯỜNG TRỰC 24/24 (RT) & THEO DÕI NGÀY NGHỈ (O ➔ B) — KHÔNG NGHỈ BÙ T7/CN', color: 'bg-purple-50 text-purple-900 border-purple-200' }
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

    const shiftLabelMap = {
      'LM1': 'Nguyên ngày<br><span class="text-[10px] font-normal text-slate-500">(7h00-16h00)</span>',
      'LM2': 'Sáng (6h-12h)<br><span class="text-[10px] font-normal text-slate-500">Chiều về sớm</span>',
      'LM3': 'Sáng (7h-12h)<br><span class="text-[10px] font-normal text-slate-500">(Bỏ khi 5 người)</span>',
      'QC_6AM': 'Đầu ngày<br><span class="text-[10px] font-normal text-slate-500">(6h00-7h00)</span>',
      'PM1': 'Nguyên ngày<br><span class="text-[10px] font-normal text-slate-500">(7h00-16h00)</span>',
      'PM2': 'Nguyên ngày<br><span class="text-[10px] font-normal text-slate-500">(7h00-16h00)</span>',
      'SIGN': 'Nguyên ngày<br><span class="text-[10px] font-normal text-slate-500">(7h00-16h00)</span>',
      'WAREHOUSE': 'Chiều Thứ 5<br><span class="text-[10px] font-normal text-slate-500">(13h00-16h00)</span>',
      'QUALITY_2429': 'Chiều<br><span class="text-[10px] font-normal text-slate-500">(13h00-17h00)</span>',
      'ON_DUTY': '24/24h (RT)',
      'OFF_24H': 'Chấm RT',
      'WEEKLY_COMP': 'Chấm O<br><span class="text-[10px] font-normal text-purple-600">(Tuần sau ➔ B)</span>'
    };

    const shifts = (pos.category === 'direct') ? ['truc'] : ['sang'];

    shifts.forEach((shift, sIdx) => {
      const shiftName = shiftLabelMap[pos.code] || (shift === 'truc' ? '24/24h' : 'Nguyên ngày');
      const shiftColor = shift === 'truc' ? 'text-purple-700 font-bold' : 'text-sky-700 font-semibold';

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
          if (assignment && (assignment.full_name || assignment.note)) {
            const noteHtml = assignment.note ? `<div class="mt-0.5 text-[10px] italic text-slate-600 leading-tight">${assignment.note}</div>` : '';
            if (assignment.full_name) {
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
              html += `<div class="py-1 px-1.5 bg-slate-50 text-slate-500 rounded text-[11px] italic leading-tight">${assignment.note}</div>`;
            }
          } else {
            html += `<span class="text-slate-300 text-[11px] italic">—</span>`;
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

window.openGiaoBanModal = function() {
  let modal = document.getElementById('giao-ban-modal');
  if (!modal) {
    modal = document.createElement('div');
    modal.id = 'giao-ban-modal';
    modal.className = 'fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-xs flex items-center justify-center p-2 sm:p-4 overflow-y-auto';
    document.body.appendChild(modal);
  }

  const dateVal = document.getElementById('ho-date')?.value || formatDateToISO(new Date());
  const parts = dateVal.split('-');
  const dStr = parts.length === 3 ? `${parts[2]}/${parts[1]}/${parts[0]}` : '……/……/2026';
  const outEl = document.getElementById('ho-outgoing-user');
  const inEl = document.getElementById('ho-incoming-user');
  const outName = outEl && outEl.selectedIndex > 0 ? outEl.options[outEl.selectedIndex].text : '';
  const inName = inEl && inEl.selectedIndex > 0 ? inEl.options[inEl.selectedIndex].text : '';
  const eqNote = document.getElementById('ho-equipment')?.value?.trim() || '';
  const smpNote = document.getElementById('ho-samples')?.value?.trim() || '';
  const extraNote = document.getElementById('ho-notes')?.value?.trim() || '';

  let saved = {};
  try { saved = JSON.parse(localStorage.getItem('giaoBanDraft_' + dateVal) || '{}'); } catch (e) {}

  const v = (k, def = '') => (saved[k] !== undefined ? saved[k] : def).replace(/"/g, '&quot;');
  const chk = (k, def = false) => (saved[k] !== undefined ? saved[k] : def) ? 'checked' : '';

  modal.classList.remove('hidden');
  modal.innerHTML = `
    <div class="bg-white rounded-2xl shadow-2xl border border-slate-200 w-full max-w-5xl max-h-[92vh] flex flex-col overflow-hidden">
      <div class="bg-gradient-to-r from-sky-800 to-indigo-800 px-5 py-3.5 text-white flex items-center justify-between shrink-0">
        <div>
          <h3 class="font-extrabold text-sm sm:text-base uppercase">📝 Nhập Online &amp; In Biên Bản Bàn Giao Tua Trực (${dStr})</h3>
          <p class="text-[11px] text-sky-100">Các bạn nhập trực tiếp số liệu bên dưới rồi bấm <b>"🖨️ In Biên Bản A4"</b> (tự động lưu nháp trên máy).</p>
        </div>
        <button onclick="document.getElementById('giao-ban-modal').classList.add('hidden')" class="px-2.5 py-1 rounded-lg bg-white/15 hover:bg-white/25 font-bold text-xs">✕ Đóng</button>
      </div>

      <div id="gb-form-body" class="p-4 sm:p-5 overflow-y-auto space-y-4 text-xs text-slate-800">
        <!-- Header Meta -->
        <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 bg-slate-50 p-3 rounded-xl border border-slate-200">
          <div>
            <label class="font-bold block mb-1">Giờ bàn giao:</label>
            <input id="gb-time" type="text" value="${v('gb_time', '07 giờ 00')}" class="w-full p-1.5 border rounded-lg bg-white">
          </div>
          <div>
            <label class="font-bold block mb-1">Chế độ trực:</label>
            <select id="gb-shift-mode" class="w-full p-1.5 border rounded-lg bg-white">
              <option value="day" ${v('gb_shift_mode') === 'day' ? 'selected' : ''}>Ca ngày (07h–16h)</option>
              <option value="night" ${v('gb_shift_mode', 'night') === 'night' ? 'selected' : ''}>Ca đêm (16h–07h)</option>
            </select>
          </div>
          <div>
            <label class="font-bold block mb-1">KTV ra trực bàn giao:</label>
            <input id="gb-out-name" type="text" value="${v('gb_out_name', outName)}" placeholder="Họ tên KTV ra trực" class="w-full p-1.5 border rounded-lg bg-white">
          </div>
          <div>
            <label class="font-bold block mb-1">KTV nhận trực tiếp nhận:</label>
            <input id="gb-in-name" type="text" value="${v('gb_in_name', inName)}" placeholder="Họ tên KTV nhận trực" class="w-full p-1.5 border rounded-lg bg-white">
          </div>
        </div>

        <!-- A.1 -->
        <div>
          <h4 class="font-extrabold text-sky-900 uppercase mb-2">A.1. Báo cáo số liệu chuyên môn (Ngày ${dStr})</h4>
          <div class="grid grid-cols-2 sm:grid-cols-4 gap-2 mb-2">
            <div><label class="block text-[11px] font-semibold">XN nội trú (ca)</label><input id="gb-n-noitru" value="${v('gb_n_noitru')}" class="w-full p-1.5 border rounded"></div>
            <div><label class="block text-[11px] font-semibold">XN ngoại trú (ca)</label><input id="gb-n-ngoaitru" value="${v('gb_n_ngoaitru')}" class="w-full p-1.5 border rounded"></div>
            <div><label class="block text-[11px] font-semibold">Khám sức khỏe (ca)</label><input id="gb-n-ksk" value="${v('gb_n_ksk')}" class="w-full p-1.5 border rounded"></div>
            <div><label class="block text-[11px] font-semibold">Tổng số XN gửi (ca)</label><input id="gb-n-gui" value="${v('gb_n_gui')}" class="w-full p-1.5 border rounded"></div>
          </div>
          <div class="grid grid-cols-3 sm:grid-cols-9 gap-2">
            <div><label class="block text-[10px]">Vi sinh</label><input id="gb-visinh" value="${v('gb_visinh')}" class="w-full p-1 border rounded"></div>
            <div><label class="block text-[10px]">Ký sinh trùng</label><input id="gb-kst" value="${v('gb_kst')}" class="w-full p-1 border rounded"></div>
            <div><label class="block text-[10px]">PCR</label><input id="gb-pcr" value="${v('gb_pcr')}" class="w-full p-1 border rounded"></div>
            <div><label class="block text-[10px]">Sinh hóa</label><input id="gb-sh" value="${v('gb_sh')}" class="w-full p-1 border rounded"></div>
            <div><label class="block text-[10px]">Huyết học</label><input id="gb-hh" value="${v('gb_hh')}" class="w-full p-1 border rounded"></div>
            <div><label class="block text-[10px]">Miễn dịch</label><input id="gb-md" value="${v('gb_md')}" class="w-full p-1 border rounded"></div>
            <div><label class="block text-[10px]">Đông máu</label><input id="gb-dm" value="${v('gb_dm')}" class="w-full p-1 border rounded"></div>
            <div><label class="block text-[10px]">Khí máu</label><input id="gb-km" value="${v('gb_km')}" class="w-full p-1 border rounded"></div>
            <div><label class="block text-[10px]">Tiền sản</label><input id="gb-ts" value="${v('gb_ts')}" class="w-full p-1 border rounded"></div>
          </div>
        </div>

        <!-- A.2 -->
        <div>
          <h4 class="font-extrabold text-sky-900 uppercase mb-2">A.2. Kiểm kê chế phẩm máu (Tủ Haier HXC-106: 2–6°C) &amp; NB truyền máu</h4>
          <table class="w-full border-collapse border border-slate-300 text-[11px] mb-2">
            <thead class="bg-slate-100">
              <tr>
                <th class="border p-1.5 text-left">Chế phẩm máu</th>
                <th class="border p-1.5 w-14">Nhóm A</th><th class="border p-1.5 w-14">Nhóm B</th><th class="border p-1.5 w-14">Nhóm O</th><th class="border p-1.5 w-14">Nhóm AB</th>
                <th class="border p-1.5 w-24">Lĩnh / Mua mới</th><th class="border p-1.5">Hạn dùng / Ghi chú</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td class="border p-1 font-semibold">Khối hồng cầu lắng (HCL 250/350ml)</td>
                <td class="border p-1"><input id="gb-hcl-a" value="${v('gb_hcl_a')}" class="w-full p-1 border rounded text-center"></td>
                <td class="border p-1"><input id="gb-hcl-b" value="${v('gb_hcl_b')}" class="w-full p-1 border rounded text-center"></td>
                <td class="border p-1"><input id="gb-hcl-o" value="${v('gb_hcl_o')}" class="w-full p-1 border rounded text-center"></td>
                <td class="border p-1"><input id="gb-hcl-ab" value="${v('gb_hcl_ab')}" class="w-full p-1 border rounded text-center"></td>
                <td class="border p-1"><input id="gb-hcl-mua" value="${v('gb_hcl_mua')}" class="w-full p-1 border rounded"></td>
                <td class="border p-1"><input id="gb-hcl-note" value="${v('gb_hcl_note')}" class="w-full p-1 border rounded"></td>
              </tr>
              <tr>
                <td class="border p-1 font-semibold">Huyết tương tươi đông lạnh (HTĐL)</td>
                <td class="border p-1"><input id="gb-ht-a" value="${v('gb_ht_a')}" class="w-full p-1 border rounded text-center"></td>
                <td class="border p-1"><input id="gb-ht-b" value="${v('gb_ht_b')}" class="w-full p-1 border rounded text-center"></td>
                <td class="border p-1"><input id="gb-ht-o" value="${v('gb_ht_o')}" class="w-full p-1 border rounded text-center"></td>
                <td class="border p-1"><input id="gb-ht-ab" value="${v('gb_ht_ab')}" class="w-full p-1 border rounded text-center"></td>
                <td class="border p-1"><input id="gb-ht-mua" value="${v('gb_ht_mua')}" class="w-full p-1 border rounded"></td>
                <td class="border p-1"><input id="gb-ht-note" value="${v('gb_ht_note')}" class="w-full p-1 border rounded"></td>
              </tr>
            </tbody>
          </table>
          <div class="text-[11px] font-bold mb-1">Danh sách NB truyền máu cần lưu ý (nếu có):</div>
          <textarea id="gb-blood-patients" rows="2" placeholder="VD: 01 | Nguyễn Văn A | 55 | ICU | 1 HCL O+ | Túi ..." class="w-full p-1.5 border rounded-lg">${saved['gb_blood_patients'] || ''}</textarea>
        </div>

        <!-- B -->
        <div>
          <h4 class="font-extrabold text-sky-900 uppercase mb-2">B. Tình trạng thiết bị, chuỗi lạnh, hóa chất &amp; ATSH Cấp II</h4>
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-3 mb-2">
            <div class="p-2.5 border rounded-xl bg-slate-50 space-y-1.5">
              <label class="flex items-center gap-2 font-semibold"><input type="checkbox" id="gb-eq-ok" ${chk('gb_eq_ok', true)}> Các máy XN đầy đủ, hoạt động tốt</label>
              <label class="flex items-center gap-2 font-semibold"><input type="checkbox" id="gb-lis-ok" ${chk('gb_lis_ok', true)}> Thiết bị hỗ trợ &amp; LIS LeoHospital V2.0 ổn định</label>
              <label class="flex items-center gap-2 font-semibold"><input type="checkbox" id="gb-temp-ok" ${chk('gb_temp_ok', true)}> Nhiệt độ chuỗi lạnh đạt giới hạn cho phép</label>
              <input id="gb-eq-note" value="${v('gb_eq_note', eqNote)}" placeholder="Ghi chú lỗi máy / xử lý..." class="w-full p-1.5 border rounded bg-white">
            </div>
            <div class="p-2.5 border rounded-xl bg-slate-50 space-y-1.5">
              <div class="grid grid-cols-2 gap-2">
                <div><label class="text-[10px] font-bold">Tủ HC (2–8°C)</label><input id="gb-t-hc" value="${v('gb_t_hc', '4.5')}" class="w-full p-1 border rounded bg-white"></div>
                <div><label class="text-[10px] font-bold">Tủ máu (2–6°C)</label><input id="gb-t-mau" value="${v('gb_t_mau', '4.0')}" class="w-full p-1 border rounded bg-white"></div>
                <div><label class="text-[10px] font-bold">Tủ âm (-20°C)</label><input id="gb-t-am" value="${v('gb_t_am', '-20')}" class="w-full p-1 border rounded bg-white"></div>
                <div><label class="text-[10px] font-bold">Phòng máy (°C)</label><input id="gb-t-pm" value="${v('gb_t_pm', '24')}" class="w-full p-1 border rounded bg-white"></div>
              </div>
            </div>
          </div>
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-3 mb-2">
            <div>
              <label class="font-bold block mb-1">Hóa chất, VTTH &amp; Hộp chống sốc:</label>
              <label class="inline-flex items-center gap-1.5 mr-3"><input type="checkbox" id="gb-hc-ok" ${chk('gb_hc_ok', true)}> Đầy đủ</label>
              <input id="gb-hc-note" value="${v('gb_hc_note', extraNote)}" placeholder="Tên hóa chất / số lô / SL cần bổ sung (nếu thiếu)..." class="w-full p-1.5 border rounded mt-1">
            </div>
            <div>
              <label class="font-bold block mb-1">Mẫu đang chạy dở / Gửi Hòa Hảo - Thiên Ân:</label>
              <input id="gb-smp-note" value="${v('gb_smp_note', smpNote)}" placeholder="Ghi chú mẫu tồn / mẫu gửi..." class="w-full p-1.5 border rounded">
              <div class="flex flex-wrap gap-3 mt-1.5 text-[11px]">
                <label class="inline-flex items-center gap-1"><input type="checkbox" id="gb-cln-1" ${chk('gb_cln_1', true)}> Khử khuẩn mặt bàn</label>
                <label class="inline-flex items-center gap-1"><input type="checkbox" id="gb-cln-2" ${chk('gb_cln_2', true)}> Đóng gói chất thải</label>
                <label class="inline-flex items-center gap-1"><input type="checkbox" id="gb-cln-3" ${chk('gb_cln_3', true)}> Khóa kho hóa chất</label>
              </div>
            </div>
          </div>
          <div>
            <label class="font-bold block mb-1">Ca bất thường / Giá trị nguy kịch (Read-back &lt; 15 phút) / Mẫu từ chối (nếu có):</label>
            <textarea id="gb-critical" rows="2" placeholder="VD: 01 | 240012 | Trần Văn B | Cấp cứu | K+ 6.8 mmol/L | Đã báo BS lúc 22h15" class="w-full p-1.5 border rounded-lg">${saved['gb_critical'] || ''}</textarea>
          </div>
        </div>

        <!-- C -->
        <div>
          <h4 class="font-extrabold text-sky-900 uppercase mb-2">C. Nội dung báo cáo giao ban khoa &amp; Ý kiến chỉ đạo</h4>
          <div class="grid grid-cols-1 sm:grid-cols-3 gap-2 mb-2">
            <div><label class="font-semibold">Giờ họp giao ban:</label><input id="gb-meet-time" value="${v('gb_meet_time', '07 giờ 15')}" class="w-full p-1.5 border rounded"></div>
            <div><label class="font-semibold">Nhân sự có mặt:</label><input id="gb-present" value="${v('gb_present', '07/07')}" class="w-full p-1.5 border rounded"></div>
            <div><label class="font-semibold">Vắng (nếu có):</label><input id="gb-absent" value="${v('gb_absent', 'Không')}" class="w-full p-1.5 border rounded"></div>
          </div>
          <div class="space-y-2">
            <div><label class="font-semibold">1. Báo cáo tình hình hoạt động &amp; Chỉ đạo BV:</label><textarea id="gb-c1" rows="2" class="w-full p-1.5 border rounded">${saved['gb_c1'] || ''}</textarea></div>
            <div><label class="font-semibold">2. Ý kiến đề xuất nhân viên &amp; Lãnh đạo khoa:</label><textarea id="gb-c2" rows="2" class="w-full p-1.5 border rounded">${saved['gb_c2'] || ''}</textarea></div>
            <div><label class="font-semibold">3. Kết luận của Trưởng khoa / Chủ trì giao ban:</label><textarea id="gb-c3" rows="2" class="w-full p-1.5 border rounded">${saved['gb_c3'] || ''}</textarea></div>
          </div>
        </div>
      </div>

      <div class="px-5 py-3 bg-slate-100 border-t border-slate-200 flex flex-wrap items-center justify-end gap-2 shrink-0">
        <button onclick="saveGiaoBanDraft('${dateVal}')" class="px-3.5 py-2 bg-slate-700 hover:bg-slate-800 text-white font-bold rounded-xl text-xs">💾 Lưu Nháp</button>
        <button onclick="printGiaoBanFromModal('${dateVal}', '${dStr}')" class="px-4 py-2 bg-sky-700 hover:bg-sky-800 text-white font-bold rounded-xl text-xs shadow">🖨️ In Biên Bản A4 (Đã Điền)</button>
      </div>
    </div>
  `;
};

window.saveGiaoBanDraft = function(dateVal) {
  const ids = [
    'gb-time','gb-shift-mode','gb-out-name','gb-in-name',
    'gb-n-noitru','gb-n-ngoaitru','gb-n-ksk','gb-n-gui',
    'gb-visinh','gb-kst','gb-pcr','gb-sh','gb-hh','gb-md','gb-dm','gb-km','gb-ts',
    'gb-hcl-a','gb-hcl-b','gb-hcl-o','gb-hcl-ab','gb-hcl-mua','gb-hcl-note',
    'gb-ht-a','gb-ht-b','gb-ht-o','gb-ht-ab','gb-ht-mua','gb-ht-note',
    'gb-blood-patients','gb-eq-note','gb-t-hc','gb-t-mau','gb-t-am','gb-t-pm',
    'gb-hc-note','gb-smp-note','gb-critical','gb-meet-time','gb-present','gb-absent','gb-c1','gb-c2','gb-c3'
  ];
  const chks = ['gb-eq-ok','gb-lis-ok','gb-temp-ok','gb-hc-ok','gb-cln-1','gb-cln-2','gb-cln-3'];
  const data = {};
  ids.forEach(id => {
    const el = document.getElementById(id);
    if (el) data[id.replace(/-/g, '_')] = el.value;
  });
  chks.forEach(id => {
    const el = document.getElementById(id);
    if (el) data[id.replace(/-/g, '_')] = el.checked;
  });
  localStorage.setItem('giaoBanDraft_' + dateVal, JSON.stringify(data));
  showToast('Đã lưu nháp biên bản giao ban!', 'success');
  return data;
};

window.printGiaoBanFromModal = function(dateVal, dStr) {
  const d = saveGiaoBanDraft(dateVal);
  const esc = s => String(s || '').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/\n/g,'<br>');
  const outName = d.gb_out_name || '………………………………';
  const inName = d.gb_in_name || '………………………………';
  const isDay = d.gb_shift_mode === 'day';

  const parsePipeRows = (txt, cols) => {
    const lines = String(txt || '').split('\n').map(l => l.trim()).filter(Boolean);
    let html = '';
    for (let i = 0; i < Math.max(3, lines.length); i++) {
      const cells = lines[i] ? lines[i].split('|').map(c => c.trim()) : [];
      html += '<tr>';
      for (let c = 0; c < cols; c++) {
        const val = c === 0 ? (cells[0] || `0${i+1}`) : (cells[c] || '');
        html += `<td${c===0?' style="text-align:center;"':''}>${esc(val)}</td>`;
      }
      html += '</tr>';
    }
    return html;
  };

  const win = window.open('', '_blank', 'width=960,height=1100');
  if (!win) return;
  win.document.write(`<!DOCTYPE html><html lang="vi"><head><meta charset="UTF-8"><title>Biên bản bàn giao tua trực - ${dStr}</title>
  <style>
    @page { size: A4 portrait; margin: 12mm 14mm 12mm 18mm; }
    body { font-family: "Times New Roman", serif; font-size: 11pt; color: #000; line-height: 1.28; margin: 0; }
    table { width: 100%; border-collapse: collapse; margin-bottom: 5px; font-size: 9.8pt; }
    th, td { border: 1px solid #16365C; padding: 3.5px 5px; vertical-align: middle; }
    th { background: #EEF3F8; color: #16365C; font-weight: bold; text-align: center; }
    .no-bdr td { border: none !important; }
    h2 { text-align: center; color: #16365C; font-size: 14.5pt; margin: 4px 0 6px; text-transform: uppercase; }
    .sec { color: #16365C; font-weight: bold; margin: 7px 0 2px; font-size: 10.5pt; }
    .sub { color: #1F4E79; font-weight: bold; margin: 4px 0 2px; font-size: 10pt; }
    .box { min-height: 30px; border: 1px solid #16365C; padding: 4px 6px; margin-bottom: 4px; font-size: 10pt; }
    .sig td { height: 70px; vertical-align: top; text-align: center; }
    .sig-name { margin-top: 38px; font-weight: bold; }
  </style></head><body>
  <table class="no-bdr"><tr>
    <td style="width:14%;text-align:center;"><img src="/static/assets/logo.png" style="width:50px;height:50px;object-fit:contain;"></td>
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
    <tr><td style="width:50%;">Thời gian bàn giao: ${esc(d.gb_time || '…… giờ ……')}, ngày ${dStr}</td><td>Chế độ trực: ${isDay?'☑':'☐'} Ca ngày (07h–16h) &nbsp; ${!isDay?'☑':'☐'} Ca đêm (16h–07h)</td></tr>
    <tr><td><b>KTV ra trực:</b> ${esc(outName)}</td><td><b>KTV nhận trực:</b> ${esc(inName)}</td></tr>
  </table>
  <div class="sec">A. BÁO CÁO TRỰC NGÀY ${dStr}</div>
  <div class="sub">1. Báo cáo số liệu chuyên môn:</div>
  <table>
    <tr><th colspan="2">Tổng số XN nội trú</th><th colspan="2">Tổng số XN ngoại trú</th><th>Khám sức khỏe (KSK)</th><th>Tổng số XN gửi</th></tr>
    <tr><td colspan="2" style="text-align:center;">${esc(d.gb_n_noitru || '………')} ca</td><td colspan="2" style="text-align:center;">${esc(d.gb_n_ngoaitru || '………')} ca</td><td style="text-align:center;">${esc(d.gb_n_ksk || '………')} ca</td><td style="text-align:center;">${esc(d.gb_n_gui || '………')} ca</td></tr>
    <tr><td><b>Vi sinh (nuôi cấy)</b></td><td style="text-align:center;">${esc(d.gb_visinh)}</td><td><b>Sinh hóa</b></td><td style="text-align:center;">${esc(d.gb_sh)}</td><td><b>Đông máu</b></td><td style="text-align:center;">${esc(d.gb_dm)}</td></tr>
    <tr><td><b>Ký sinh trùng</b></td><td style="text-align:center;">${esc(d.gb_kst)}</td><td><b>Huyết học</b></td><td style="text-align:center;">${esc(d.gb_hh)}</td><td><b>Khí máu</b></td><td style="text-align:center;">${esc(d.gb_km)}</td></tr>
    <tr><td><b>PCR</b></td><td style="text-align:center;">${esc(d.gb_pcr)}</td><td><b>Miễn dịch</b></td><td style="text-align:center;">${esc(d.gb_md)}</td><td><b>Tiền sản</b></td><td style="text-align:center;">${esc(d.gb_ts)}</td></tr>
  </table>
  <div class="sub">2. Báo cáo mua, sử dụng và tồn kho chế phẩm máu (Tủ trữ máu Haier HXC-106: 2°C – 6°C)</div>
  <table>
    <tr><th>Chế phẩm máu</th><th>Nhóm A</th><th>Nhóm B</th><th>Nhóm O</th><th>Nhóm AB</th><th>Lĩnh / Mua mới</th><th>Hạn dùng / Ghi chú</th></tr>
    <tr><td>Khối hồng cầu lắng (HCL 250 / 350 ml)</td><td style="text-align:center;">${esc(d.gb_hcl_a)}</td><td style="text-align:center;">${esc(d.gb_hcl_b)}</td><td style="text-align:center;">${esc(d.gb_hcl_o)}</td><td style="text-align:center;">${esc(d.gb_hcl_ab)}</td><td>${esc(d.gb_hcl_mua)}</td><td>${esc(d.gb_hcl_note)}</td></tr>
    <tr><td>Huyết tương tươi đông lạnh (HTĐL)</td><td style="text-align:center;">${esc(d.gb_ht_a)}</td><td style="text-align:center;">${esc(d.gb_ht_b)}</td><td style="text-align:center;">${esc(d.gb_ht_o)}</td><td style="text-align:center;">${esc(d.gb_ht_ab)}</td><td>${esc(d.gb_ht_mua)}</td><td>${esc(d.gb_ht_note)}</td></tr>
  </table>
  <table>
    <tr><th style="width:36px;">STT</th><th>Họ và tên người bệnh</th><th style="width:45px;">Tuổi</th><th>Khoa / Phòng</th><th>Chế phẩm, Nhóm máu &amp; SL</th><th>Mã túi máu / Ghi chú phản ứng</th></tr>
    ${parsePipeRows(d.gb_blood_patients, 6)}
  </table>
  <div class="sec">B. TÌNH TRẠNG THIẾT BỊ, HÓA CHẤT, CA BẤT THƯỜNG VÀ VỆ SINH ATSH CẤP II</div>
  <table>
    <tr><th>Hạng mục kiểm tra</th><th>Đánh giá trạng thái</th><th>Ghi chú lỗi / Nhiệt độ thực tế / Xử lý</th></tr>
    <tr><td>Các máy xét nghiệm (Huyết học, Sinh hóa, Miễn dịch, KST, Nước tiểu, Đông máu)</td><td>${d.gb_eq_ok?'☑':'☐'} Đầy đủ, hoạt động tốt<br>${!d.gb_eq_ok?'☑':'☐'} Có thiết bị hư hỏng / báo lỗi</td><td>${esc(d.gb_eq_note)}</td></tr>
    <tr><td>Thiết bị hỗ trợ &amp; Phần mềm LIS LeoHospital V2.0</td><td>${d.gb_lis_ok?'☑':'☐'} Ổn định, kết nối tốt<br>${!d.gb_lis_ok?'☑':'☐'} Gián đoạn / Lỗi kết nối</td><td></td></tr>
    <tr><td>Nhiệt độ chuỗi lạnh: Tủ HC (2–8°C), Tủ máu (2–6°C), Tủ âm (-20°C), Phòng máy</td><td>${d.gb_temp_ok?'☑':'☐'} Đạt giới hạn cho phép<br>${!d.gb_temp_ok?'☑':'☐'} Vượt ngưỡng nhiệt độ</td><td>Tủ HC: ${esc(d.gb_t_hc)}°C | Tủ máu: ${esc(d.gb_t_mau)}°C<br>Tủ âm: ${esc(d.gb_t_am)}°C | Phòng máy: ${esc(d.gb_t_pm)}°C</td></tr>
  </table>
  <table>
    <tr><th style="width:42%;">Trạng thái hóa chất, VTTH &amp; Hộp chống sốc</th><th>Chi tiết hóa chất / vật tư cận mức hoặc thiếu cần bổ sung</th></tr>
    <tr><td>${d.gb_hc_ok?'☑':'☐'} Hóa chất, VTTH &amp; Hộp chống sốc đầy đủ<br>${!d.gb_hc_ok?'☑':'☐'} Có hóa chất / vật tư thiếu hoặc cận hạn</td><td>${esc(d.gb_hc_note)}</td></tr>
  </table>
  <table>
    <tr><th style="width:36px;">STT</th><th>Mã BN / SID</th><th>Họ và tên người bệnh</th><th>Khoa / Phòng</th><th>Chỉ số nguy kịch / Bất thường</th><th>Giờ báo BS &amp; Hướng xử lý</th></tr>
    ${parsePipeRows(d.gb_critical, 6)}
  </table>
  <div style="font-size:9.8pt;margin-bottom:5px;">
    • Mẫu đang chạy dở / Mẫu chuyển gửi PXN tham chiếu (Hòa Hảo / Thiên Ân): ${esc(d.gb_smp_note || 'Không')}<br>
    • Vệ sinh cuối ca: ${d.gb_cln_1?'☑':'☐'} Khử khuẩn mặt bàn &nbsp;&nbsp; ${d.gb_cln_2?'☑':'☐'} Đóng gói &amp; bàn giao chất thải y tế &nbsp;&nbsp; ${d.gb_cln_3?'☑':'☐'} Khóa an toàn kho hóa chất
  </div>
  <div class="sec">C. NỘI DUNG BÁO CÁO GIAO BAN KHOA VÀ Ý KIẾN CHỈ ĐẠO</div>
  <div style="font-size:9.8pt;margin-bottom:3px;">• Thời gian họp giao ban khoa: ${esc(d.gb_meet_time || '……')}, ngày ${dStr} &nbsp;|&nbsp; Nhân sự có mặt: ${esc(d.gb_present || '……/……')} &nbsp;(Vắng: ${esc(d.gb_absent || 'Không')})</div>
  <div><b>1. Báo cáo tình hình hoạt động của khoa và triển khai chỉ đạo của Bệnh viện:</b></div>
  <div class="box">${esc(d.gb_c1)}</div>
  <div><b>2. Ý kiến đề xuất của nhân viên và ý kiến của Lãnh đạo khoa:</b></div>
  <div class="box">${esc(d.gb_c2)}</div>
  <div><b>3. Kết luận của Trưởng khoa / Chủ trì giao ban:</b></div>
  <div class="box">${esc(d.gb_c3)}</div>
  <div style="font-style:italic;margin:4px 0;font-size:9.8pt;">Biên bản bàn giao và giao ban kết thúc cùng ngày, đã thông qua các thành viên thống nhất ký tên.</div>
  <table class="sig">
    <tr><th>KTV RA TRỰC BÀN GIAO</th><th>KTV NHẬN TRỰC TIẾP NHẬN</th><th>XÁC NHẬN GIAO BAN KHOA</th></tr>
    <tr>
      <td><i>(Ký, ghi rõ họ tên)</i><div class="sig-name">${esc(outName)}</div></td>
      <td><i>(Ký, ghi rõ họ tên)</i><div class="sig-name">${esc(inName)}</div></td>
      <td><b>KTV Trưởng / Trưởng khoa XN</b><div class="sig-name">CN. Nguyễn Trường Duy / CN. Lê Đình Tú</div></td>
    </tr>
  </table>
  <script>window.onload = function(){ window.print(); };</script></body></html>`);
  win.document.close();
};
