var token = localStorage.getItem('token');
var user = JSON.parse(localStorage.getItem('user'));
var page = 1, search = '', statusFilter = '', clients = [], orders = [];
var content = document.getElementById('content');
var statusNames = {new: 'Новый', in_progress: 'В работе', done: 'Выполнен', cancelled: 'Отменён'};

window.addEventListener('unhandledrejection', function (e) { alert(e.reason.message); });
function val(id) { return document.getElementById(id).value; }

function esc(t) {
  return String(t).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}

async function api(url, method, body) {
  var headers = {'Content-Type': 'application/json'};
  if (token) headers['Authorization'] = 'Bearer ' + token;
  var r = await fetch('/api' + url, {method: method || 'GET', headers: headers,
                                     body: body ? JSON.stringify(body) : undefined});
  if (r.status === 204) return null;
  var data = await r.json();
  if (!r.ok) {
    if (r.status === 401 && token) logout();
    throw new Error(typeof data.detail === 'string' ? data.detail : 'Проверьте заполнение полей');
  }
  return data;
}

function menu() {
  var h = '<a class="btn btn-sm btn-outline-light" href="#/rates">Курсы</a>';
  if (user) {
    h += '<a class="btn btn-sm btn-outline-light" href="#/orders">Заказы</a>';
    if (user.role == 'admin') h += '<a class="btn btn-sm btn-outline-light" href="#/admin">Админ</a>';
    h += '<button class="btn btn-sm btn-light" onclick="logout()">Выйти (' + esc(user.name) + ')</button>';
  } else {
    h += '<a class="btn btn-sm btn-light" href="#/login">Вход</a>';
    h += '<a class="btn btn-sm btn-outline-light" href="#/register">Регистрация</a>';
  }
  document.getElementById('menu').innerHTML = h;
}

async function showRates() {
  var rates = await api('/rates');
  var h = '<h3>Курсы валют ЦБ РФ</h3><table class="table table-bordered bg-white w-auto">';
  for (var c in rates) h += '<tr><td>' + c + '</td><td>' + rates[c].toFixed(4) + '</td></tr>';
  content.innerHTML = h + '</table>';
}

function showAuth(isReg) {
  content.innerHTML = '<div class="card mx-auto w-100" style="max-width:400px"><div class="card-body">' +
    '<h3>' + (isReg ? 'Регистрация' : 'Вход') + '</h3>' +
    (isReg ? '<input id="name" class="form-control mb-2" placeholder="Имя">' : '') +
    '<input id="email" class="form-control mb-2" placeholder="Email">' +
    '<input id="password" type="password" class="form-control mb-3" placeholder="Пароль">' +
    '<button class="btn btn-primary w-100" onclick="submitAuth(' + isReg + ')">Отправить</button>' +
    '</div></div>';
}

async function submitAuth(isReg) {
  var data = {email: val('email'), password: val('password')};
  if (isReg) {
    data.name = val('name');
    await api('/auth/register', 'POST', data);
    alert('Регистрация прошла успешно, теперь войдите');
    location.hash = '#/login';
  } else {
    var res = await api('/auth/login', 'POST', data);
    token = res.access_token;
    user = res.user;
    localStorage.setItem('token', token);
    localStorage.setItem('user', JSON.stringify(user));
    location.hash = '#/orders';
    route();
  }
}

function logout() {
  token = null;
  user = null;
  localStorage.clear();
  location.hash = '#/login';
  route();
}

async function showOrders() {
  if (!user) { location.hash = '#/login'; return; }
  clients = await api('/clients');
  content.innerHTML =
    '<div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-3"><h3 class="m-0">Заказы</h3><div class="d-flex gap-2">' +
    '<button class="btn btn-outline-secondary" onclick="addClient()">+ Клиент</button>' +
    '<button class="btn btn-primary" onclick="orderForm(0)">+ Заказ</button></div></div>' +
    '<div class="row g-2 mb-3"><div class="col-12 col-md-6"><input id="search" class="form-control" placeholder="Поиск по названию" value="' + esc(search) + '"></div>' +
    '<div class="col-6 col-md-3">' + select('status-filter', [['', 'Все статусы']].concat(Object.entries(statusNames)), statusFilter) + '</div>' +
    '<div class="col-6 col-md-3"><button class="btn btn-primary w-100" onclick="doSearch()">Найти</button></div></div>' +
    '<div id="form"></div><div id="table"></div>';
  loadOrders();
}

function doSearch() { search = val('search'); statusFilter = val('status-filter'); page = 1; loadOrders(); }
function changePage(step) { page += step; loadOrders(); }

function clientName(id) {
  for (var c of clients) if (c.id == id) return c.name;
}

async function loadOrders() {
  var d = await api('/orders?page=' + page + '&search=' + encodeURIComponent(search) + '&status=' + statusFilter);
  orders = d.items;
  var h = '<div class="table-responsive"><table class="table table-striped bg-white align-middle"><tr><th>№</th><th>Название</th><th>Клиент</th>' +
          '<th>Сумма</th><th>В рублях</th><th>Статус</th><th></th></tr>';
  for (var o of orders) {
    h += '<tr><td>' + o.id + '</td><td>' + esc(o.title) + '</td><td>' + esc(clientName(o.client_id)) + '</td>' +
         '<td>' + o.amount + ' ' + o.currency + '</td>' +
         '<td>' + (o.amount_rub === null ? '—' : o.amount_rub + ' ₽') + '</td>' +
         '<td>' + statusNames[o.status] + '</td><td><div class="d-flex gap-1">' +
         '<button class="btn btn-sm btn-outline-primary" onclick="orderForm(' + o.id + ')">Изменить</button>' +
         '<button class="btn btn-sm btn-outline-danger" onclick="deleteOrder(' + o.id + ')">Удалить</button></div></td></tr>';
  }
  h += '</table></div>' +
       '<div class="d-flex flex-wrap align-items-center gap-2"><button class="btn btn-sm btn-outline-secondary" onclick="changePage(-1)"' + (d.page <= 1 ? ' disabled' : '') + '>Назад</button> ' +
       '<span>' + d.page + ' / ' + d.pages + ' (всего ' + d.total + ')</span> ' +
       '<button class="btn btn-sm btn-outline-secondary" onclick="changePage(1)"' + (d.page >= d.pages ? ' disabled' : '') + '>Вперёд</button></div>';
  document.getElementById('table').innerHTML = h;
}

function select(id, options, selected) {
  var h = '<select id="' + id + '" class="form-select">';
  for (var op of options) {
    h += '<option value="' + op[0] + '"' + (op[0] == selected ? ' selected' : '') + '>' + esc(op[1]) + '</option>';
  }
  return h + '</select>';
}

function orderForm(id) {
  if (clients.length == 0) { alert('Сначала добавьте клиента'); return; }
  var o = {title: '', description: '', amount: '', currency: 'RUB', status: 'new', client_id: clients[0].id};
  for (var x of orders) if (x.id == id) o = x;
  var currencies = [['RUB', 'RUB'], ['USD', 'USD'], ['EUR', 'EUR'], ['CNY', 'CNY']];
  document.getElementById('form').innerHTML = '<div class="card card-body mb-3">' +
    '<h5>' + (id ? 'Заказ №' + id : 'Новый заказ') + '</h5>' +
    '<input id="title" class="form-control mb-2" placeholder="Название" value="' + esc(o.title) + '">' +
    '<textarea id="description" class="form-control mb-2" placeholder="Описание">' + esc(o.description) + '</textarea>' +
    '<input id="amount" type="number" step="0.01" class="form-control mb-2" placeholder="Сумма" value="' + o.amount + '">' +
    '<div class="mb-2">' + select('currency', currencies, o.currency) + '</div>' +
    '<div class="mb-2">' + select('client', clients.map(function (c) { return [c.id, c.name]; }), o.client_id) + '</div>' +
    '<div class="mb-2">' + select('status', Object.entries(statusNames), o.status) + '</div>' +
    '<div><button class="btn btn-primary me-2" onclick="saveOrder(' + id + ')">Сохранить</button>' +
    '<button class="btn btn-secondary" onclick="document.getElementById(\'form\').innerHTML=\'\'">Отмена</button></div></div>';
}

async function saveOrder(id) {
  var data = {title: val('title'), description: val('description'), amount: parseFloat(val('amount')),
              currency: val('currency'), status: val('status'), client_id: parseInt(val('client'))};
  if (id) await api('/orders/' + id, 'PUT', data);
  else await api('/orders', 'POST', data);
  document.getElementById('form').innerHTML = '';
  loadOrders();
}

async function deleteOrder(id) {
  if (!confirm('Удалить заказ №' + id + '?')) return;
  await api('/orders/' + id, 'DELETE');
  loadOrders();
}

async function addClient() {
  var name = prompt('Название клиента:');
  if (!name) return;
  await api('/clients', 'POST', {name: name, phone: prompt('Телефон:') || ''});
  clients = await api('/clients');
  alert('Клиент добавлен');
}

async function showAdmin() {
  if (!user || user.role != 'admin') { location.hash = '#/orders'; return; }
  var users = await api('/admin/users');
  var h = '<h3>Пользователи</h3><div class="table-responsive"><table class="table table-striped bg-white align-middle">' +
          '<tr><th>ID</th><th>Email</th><th>Имя</th><th>Роль</th><th>Статус</th><th></th></tr>';
  for (var u of users) {
    h += '<tr><td>' + u.id + '</td><td>' + esc(u.email) + '</td><td>' + esc(u.name) + '</td><td>' + u.role + '</td>' +
         '<td>' + (u.is_active ? 'Активен' : 'Заблокирован') + '</td><td>';
    if (u.id != user.id) {
      h += '<button class="btn btn-sm btn-outline-secondary text-nowrap" onclick="setActive(' + u.id + ',' + !u.is_active + ')">' +
           (u.is_active ? 'Заблокировать' : 'Разблокировать') + '</button>';
    }
    h += '</td></tr>';
  }
  content.innerHTML = h + '</table></div>';
}

async function setActive(id, active) {
  await api('/admin/users/' + id, 'PATCH', {is_active: active});
  showAdmin();
}

function route() {
  menu();
  var h = location.hash;
  if (h == '#/login') showAuth(false);
  else if (h == '#/register') showAuth(true);
  else if (h == '#/orders') showOrders();
  else if (h == '#/admin') showAdmin();
  else showRates();
}

window.addEventListener('hashchange', route);
route();