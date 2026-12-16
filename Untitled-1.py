
import sys
import sqlite3
from datetime import date

from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout,
    QHBoxLayout, QPushButton, QLabel, QLineEdit,
    QTableWidget, QTableWidgetItem, QMessageBox,
    QSpinBox, QTabWidget, QComboBox, QInputDialog,
    QDialog, QFormLayout
)
from PySide6.QtGui import QColor

DB = "shop.db"


def connect():
    return sqlite3.connect(DB)


def create_db():
    db = connect()
    cur = db.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            login TEXT UNIQUE,
            password TEXT,
            name TEXT,
            role TEXT
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            category TEXT,
            variant TEXT,
            price REAL,
            stock INTEGER
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            order_date TEXT,
            status TEXT DEFAULT 'Новый',
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS order_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER,
            product_id INTEGER,
            quantity INTEGER,
            price REAL
        )
    """)

    users = [
        ("admin", "admin123", "Администратор", "admin"),
        ("manager1", "manager123", "Менеджер", "manager"),
        ("client01", "client123", "Иван Иванов", "client")
    ]

    for user in users:
        cur.execute(
            "INSERT OR IGNORE INTO users (login, password, name, role) VALUES (?, ?, ?, ?)",
            user
        )

    products = [
        ("Велосипед горный", "Горные", "M", 25000, 5),
        ("Велосипед горный", "Горные", "L", 27000, 4),
        ("Велосипед городской", "Городские", "M", 18000, 8),
        ("Велосипед детский", "Детские", "S", 12000, 6),
        ("Велосипед спортивный", "Спортивные", "L", 35000, 3),
        ("Шлем велосипедный", "Аксессуары", "M", 2500, 10),
        ("Перчатки велосипедные", "Аксессуары", "L", 1500, 15),
        ("Насос велосипедный", "Аксессуары", "Universal", 900, 12)
    ]

    count = cur.execute("SELECT COUNT(*) FROM products").fetchone()[0]

    if count == 0:
        cur.executemany(
            """INSERT INTO products
            (name, category, variant, price, stock)
            VALUES (?, ?, ?, ?, ?)""",
            products
        )

    db.commit()
    db.close()


class LoginDialog(QDialog):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Мир велосипедов")
        self.setFixedSize(350, 180)

        layout = QFormLayout(self)

        self.login = QLineEdit()
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.EchoMode.Password)

        layout.addRow("Логин:", self.login)
        layout.addRow("Пароль:", self.password)

        button = QPushButton("Войти")
        button.clicked.connect(self.check_login)
        layout.addRow(button)

        self.user = None

    def check_login(self):
        db = connect()
        user = db.execute(
            """SELECT id, name, role FROM users
            WHERE login = ? AND password = ?""",
            (self.login.text(), self.password.text())
        ).fetchone()
        db.close()

        if user:
            self.user = user
            self.accept()
        else:
            QMessageBox.warning(
                self, "Ошибка", "Неверный логин или пароль"
            )


class MainWindow(QMainWindow):
    def __init__(self, user):
        super().__init__()

        self.user_id = user[0]
        self.user_name = user[1]
        self.role = user[2]
        self.cart = {}

        self.setWindowTitle("Мир велосипедов")
        self.setMinimumSize(950, 600)

        main = QWidget()
        self.setCentralWidget(main)
        layout = QVBoxLayout(main)

        layout.addWidget(
            QLabel(f"Пользователь: {self.user_name} | Роль: {self.role}")
        )

        self.tabs = QTabWidget()
        layout.addWidget(self.tabs)

        self.create_catalog()
        self.create_cart()
        self.create_orders()

        self.load_products()
        self.load_orders()

    def create_catalog(self):
        page = QWidget()
        layout = QVBoxLayout(page)

        self.search = QLineEdit()
        self.search.setPlaceholderText("Поиск товара...")
        self.search.textChanged.connect(self.load_products)
        layout.addWidget(self.search)

        self.category = QComboBox()
        self.category.addItems([
            "Все категории", "Горные", "Городские",
            "Детские", "Спортивные", "Аксессуары"
        ])
        self.category.currentTextChanged.connect(self.load_products)
        layout.addWidget(self.category)

        self.sort = QComboBox()
        self.sort.addItems([
            "Сначала дешевые", "Сначала дорогие"
        ])
        self.sort.currentTextChanged.connect(self.load_products)
        layout.addWidget(self.sort)

        self.products_table = QTableWidget()
        self.products_table.setColumnCount(6)
        self.products_table.setHorizontalHeaderLabels([
            "ID", "Название", "Категория",
            "Вариант", "Цена", "Остаток"
        ])
        layout.addWidget(self.products_table)

        row = QHBoxLayout()

        self.quantity = QSpinBox()
        self.quantity.setMinimum(1)
        self.quantity.setMaximum(100)

        row.addWidget(QLabel("Количество:"))
        row.addWidget(self.quantity)

        add_button = QPushButton("В корзину")
        add_button.clicked.connect(self.add_to_cart)
        row.addWidget(add_button)

        layout.addLayout(row)

        self.tabs.addTab(page, "Каталог")

    def load_products(self):
        db = connect()

        search = self.search.text()
        category = self.category.currentText()

        query = """
            SELECT id, name, category, variant, price, stock
            FROM products
            WHERE name LIKE ?
        """
        values = [f"%{search}%"]

        if category != "Все категории":
            query += " AND category = ?"
            values.append(category)

        if self.sort.currentText() == "Сначала дорогие":
            query += " ORDER BY price DESC"
        else:
            query += " ORDER BY price ASC"

        products = db.execute(query, values).fetchall()
        db.close()

        self.products_table.setRowCount(len(products))

        for row, product in enumerate(products):
            for col, value in enumerate(product):
                item = QTableWidgetItem(str(value))
                self.products_table.setItem(row, col, item)

            if product[5] <= 3:
                for col in range(6):
                    self.products_table.item(row, col).setBackground(
                        QColor("#ff8080")
                    )

        self.products_table.resizeColumnsToContents()

    def add_to_cart(self):
        row = self.products_table.currentRow()

        if row < 0:
            QMessageBox.warning(
                self, "Ошибка", "Выберите товар"
            )
            return

        product_id = int(
            self.products_table.item(row, 0).text()
        )
        quantity = self.quantity.value()

        db = connect()
        product = db.execute(
            "SELECT name, price, stock FROM products WHERE id = ?",
            (product_id,)
        ).fetchone()
        db.close()

        if not product or quantity > product[2]:
            QMessageBox.warning(
                self, "Ошибка", "Недостаточно товара на складе"
            )
            return

        old_quantity = self.cart.get(product_id, [0, 0])[0]

        if old_quantity + quantity > product[2]:
            QMessageBox.warning(
                self, "Ошибка", "Превышен доступный остаток"
            )
            return

        self.cart[product_id] = [
            old_quantity + quantity, product[1]
        ]

        self.load_cart()
        QMessageBox.information(
            self, "Корзина", "Товар добавлен"
        )

    def create_cart(self):
        page = QWidget()
        layout = QVBoxLayout(page)

        self.cart_table = QTableWidget()
        self.cart_table.setColumnCount(4)
        self.cart_table.setHorizontalHeaderLabels([
            "ID товара", "Количество", "Цена", "Сумма"
        ])
        layout.addWidget(self.cart_table)

        buttons = QHBoxLayout()

        remove = QPushButton("Удалить позицию")
        remove.clicked.connect(self.remove_from_cart)

        checkout = QPushButton("Оформить заказ")
        checkout.clicked.connect(self.create_order)

        buttons.addWidget(remove)
        buttons.addWidget(checkout)
        layout.addLayout(buttons)

        self.total_label = QLabel("Итого: 0 руб.")
        layout.addWidget(self.total_label)

        self.tabs.addTab(page, "Корзина")

    def load_cart(self):
        self.cart_table.setRowCount(len(self.cart))
        total = 0

        for row, (product_id, data) in enumerate(self.cart.items()):
            quantity, price = data
            amount = quantity * price
            total += amount

            values = [
                product_id, quantity, price, amount
            ]

            for col, value in enumerate(values):
                self.cart_table.setItem(
                    row, col, QTableWidgetItem(str(value))
                )

        self.total_label.setText(
            f"Итого: {total:.2f} руб."
        )

    def remove_from_cart(self):
        row = self.cart_table.currentRow()

        if row < 0:
            return

        product_id = int(
            self.cart_table.item(row, 0).text()
        )

        self.cart.pop(product_id, None)
        self.load_cart()

    def create_order(self):
        if not self.cart:
            QMessageBox.warning(
                self, "Ошибка", "Корзина пуста"
            )
            return

        customer_id = self.user_id

        if self.role in ("manager", "admin"):
            db = connect()
            customers = db.execute(
                "SELECT id, name FROM users WHERE role = 'client'"
            ).fetchall()
            db.close()

            if not customers:
                return

            names = [f"{u[0]} - {u[1]}" for u in customers]

            selected, ok = QInputDialog.getItem(
                self, "Клиент", "Выберите клиента:",
                names, 0, False
            )

            if not ok:
                return

            customer_id = int(selected.split(" - ")[0])

        db = connect()
        cur = db.cursor()

        try:
            cur.execute("BEGIN")

            for product_id, data in self.cart.items():
                quantity = data[0]

                result = cur.execute(
                    "SELECT stock FROM products WHERE id = ?",
                    (product_id,)
                ).fetchone()

                if not result or result[0] < quantity:
                    raise ValueError("Недостаточно товара на складе")

            cur.execute(
                """INSERT INTO orders (user_id, order_date)
                VALUES (?, ?)""",
                (customer_id, date.today().isoformat())
            )

            order_id = cur.lastrowid

            for product_id, data in self.cart.items():
                quantity, price = data

                cur.execute(
                    """INSERT INTO order_items
                    (order_id, product_id, quantity, price)
                    VALUES (?, ?, ?, ?)""",
                    (order_id, product_id, quantity, price)
                )

                cur.execute(
                    """UPDATE products
                    SET stock = stock - ?
                    WHERE id = ?""",
                    (quantity, product_id)
                )

            db.commit()
            self.cart.clear()
            self.load_cart()
            self.load_products()
            self.load_orders()

            QMessageBox.information(
                self, "Успех", "Заказ оформлен"
            )

        except Exception as error:
            db.rollback()
            QMessageBox.warning(
                self, "Ошибка", str(error)
            )

        finally:
            db.close()

    def create_orders(self):
        page = QWidget()
        layout = QVBoxLayout(page)

        self.orders_table = QTableWidget()
        self.orders_table.setColumnCount(5)
        self.orders_table.setHorizontalHeaderLabels([
            "ID", "Дата", "Клиент", "Сумма", "Статус"
        ])
        layout.addWidget(self.orders_table)

        buttons = QHBoxLayout()

        refresh = QPushButton("Обновить")
        refresh.clicked.connect(self.load_orders)

        delete = QPushButton("Удалить заказ")
        delete.clicked.connect(self.delete_order)

        buttons.addWidget(refresh)
        buttons.addWidget(delete)

        if self.role == "admin":
            edit_date = QPushButton("Изменить дату")
            edit_date.clicked.connect(self.change_order_date)
            buttons.addWidget(edit_date)

        layout.addLayout(buttons)
        self.tabs.addTab(page, "Заказы")

    def load_orders(self):
        db = connect()

        query = """
            SELECT orders.id, orders.order_date,
            users.name, orders.status,
            SUM(order_items.quantity * order_items.price)
            FROM orders
            JOIN users ON orders.user_id = users.id
            JOIN order_items ON orders.id = order_items.order_id
        """

        values = []

        if self.role == "client":
            query += " WHERE orders.user_id = ?"
            values.append(self.user_id)

        query += " GROUP BY orders.id ORDER BY orders.id DESC"

        orders = db.execute(query, values).fetchall()
        db.close()

        self.orders_table.setRowCount(len(orders))

        for row, order in enumerate(orders):
            values = [
                order[0], order[1], order[2],
                f"{order[4]:.2f}", order[3]
            ]

            for col, value in enumerate(values):
                self.orders_table.setItem(
                    row, col, QTableWidgetItem(str(value))
                )

        self.orders_table.resizeColumnsToContents()

    def delete_order(self):
        if self.role not in ("manager", "admin"):
            return

        row = self.orders_table.currentRow()

        if row < 0:
            return

        order_id = int(
            self.orders_table.item(row, 0).text()
        )

        answer = QMessageBox.question(
            self, "Подтверждение",
            "Удалить заказ?"
        )

        if answer != QMessageBox.StandardButton.Yes:
            return

        db = connect()
        cur = db.cursor()

        try:
            cur.execute("BEGIN")

            items = cur.execute(
                """SELECT product_id, quantity
                FROM order_items WHERE order_id = ?""",
                (order_id,)
            ).fetchall()

            for product_id, quantity in items:
                cur.execute(
                    """UPDATE products
                    SET stock = stock + ?
                    WHERE id = ?""",
                    (quantity, product_id)
                )

            cur.execute(
                "DELETE FROM order_items WHERE order_id = ?",
                (order_id,)
            )

            cur.execute(
                "DELETE FROM orders WHERE id = ?",
                (order_id,)
            )

            db.commit()

            self.load_orders()
            self.load_products()

        except Exception as error:
            db.rollback()
            QMessageBox.warning(
                self, "Ошибка", str(error)
            )

        finally:
            db.close()

    def change_order_date(self):
        if self.role != "admin":
            return

        row = self.orders_table.currentRow()

        if row < 0:
            return

        order_id = int(
            self.orders_table.item(row, 0).text()
        )

        new_date, ok = QInputDialog.getText(
            self, "Дата заказа",
            "Введите дату в формате ГГГГ-ММ-ДД:"
        )

        if not ok:
            return

        try:
            date.fromisoformat(new_date)
            db = connect()

            db.execute(
                "UPDATE orders SET order_date = ? WHERE id = ?",
                (new_date, order_id)
            )

            db.commit()
            db.close()

            self.load_orders()

        except ValueError:
            QMessageBox.warning(
                self, "Ошибка", "Неверный формат даты"
            )


def main():
    app = QApplication(sys.argv)
    create_db()

    login = LoginDialog()

    if login.exec() == QDialog.DialogCode.Accepted:
        window = MainWindow(login.user)
        window.show()
        sys.exit(app.exec())


if __name__ == "__main__":
    main()
