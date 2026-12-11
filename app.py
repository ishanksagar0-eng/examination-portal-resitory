from functools import wraps

import click,re 
from flask import Flask, render_template, request, redirect, url_for, flash, session

from config import Config
from models import db, User, CATEGORIES, LEVELS, Course, Enrollment, Lesson, LessonCompletion, utc_now, role_required

csrf = CSRFProtect() #protect all POST Requests agaist CSRF Attacks.

SIGNUP_ROLES = ("student", "instructor")

USERNAME_RE = re.compile(r"^[A-Za-z0-9]{3,30}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MIN_PASSWORD_LENGTH = 8

def login_requied(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            flash("Please log in first.", "error")
            return redirect(url_for("login", next=request.path))
        return view(*args, **kwargs)
    return wrapped
def role_requied(*roles):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if g.user is None or g.user.role not in roles:
                abort(403)  # Forbidden
            return view(*args, **kwargs)
        return wrapped
    return decorator
student_required = role_required("student")
instructor_required = role_required("instructor")
admin_required = role_required("admin")

def slugify(text):
    return re.sub(r"[^a-z0-9]")

def get_enrollment(student_id, course_id):
    return db.session.scalar(
        db.select(Enrollment).where(
            Enrollment.student_id == student_id, Enrollment.course_id == course_id
        )
    )

def is_safe_next(target):
    if not target:
        return False
 # ........ App factory .......

def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config)

    db.init_app(app)
    csrf.init_app(app)  # Initialize CSRF protection

    with app.app_context():
        db.create_all()  # Create database tables for our data models

    # Runs before each request, checks if user is logged in and sets g.user accordingly
    @app.before_request
    def load_logged_in_user():
        user_id = session.get("user_id")
        if user_id is None:
            g.user = None
        else:
            g.user = User.query.get(user_id)

    #--------Public Pages ----------

    @app.route("/")
    def home():
        return redirect(url_for("course_list"))

    @app.route("/register", methods=["GET", "POST"])
    def register():
        if request.methos== "POST":
            username = request.form.get("username", "").strip()
            email = request.form.get("email", ).strip().lower()
            password = request.form.get("password", "")
            confirm = request.form.get("password", "")
            role = request.form.get("role", "student")

            error = None
            if not username or not password:
                error = "Username and password are required."
            elif len(password) < 8:
                error = "Password must be at least 8 characters long."
            elif User.query.filter_by(username=username).first() is not None:
                error = "Username already exists."
            elif User.query.filter_by(email=email).first() is not None:
                error = "Email already registered."
            elif password != confirm:
                error = "Passwords do not match."
            elif role not in ("student", "instructor"):
                error = "Invalid role selected."

            if error:
                flash(error, "error")
                return render_template("register.html", form=request.form)
            user = User(username=username, email=email, role=role)
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
            flash("Registration successful! Please log in.", "success")
            return redirect(url_for("login"))
        return render_template("register.html", form={})

        @app.route("/login", methods=["GET","POST"])
        def login():
            if g.user:
                return redirect(url_for("dashboard"))

            if request.method == "POST":
                username = request.form.get("username", "").strip()
                password = request.form.get("password", "")
                user = User.query.filter_by(username=username).first()

                if user is None or not user.check_password(password):
                    flash("Invalid username or password.", "error")
                    return render_template("login.html", form=request.form)
                if not user.is_active:
                    flash("Your account is inactive. Please contact support.", "error")
                    return render_template("login.html", form=request.form)
                
                session.clear()
                session["user_id"] = user.id
                flash(f"Welcome back, {user.username}!", "success")

                # Only follow 'next' if it's a path on our own site.
                next_page = request.args.get("next")
                if next_page and next_page.startswith("/"):
                    return redirect(next_page)  
                return redirect(url_for("dashboard"))
            return render_template("login.html", form={})

        @app.route("/logout")
        @login_required
        def logout():
            session.clear()
            flash("You have been logged out.", "success")
            return redirect(url_for("home"))

        #-------Instructor Pages ---------

        @app.route("/dashboard") 
        @login_required
        def dahboard():
            # One link for everyone; it sends each role to its own page.
            return redirct(url_for(f"{g.user.role}_dashboard"))

        @app.route("/student")
        @role_required("student")
        def instructor_dashboard():
            return render_template("dashboard.html", title="Instructor dashboard")

        @app.route("/admin")
        @role_required("admin")
        def admin_dashboard():
            users = User.query.order_by(User.id).all()
            return render_template("dashboard.html", title="Admin dashboard", users=users)
        
        @app.template_filter("price")
        def format_price(value):
            return "Free" if value == 0 else f"${value:.2f}"
        
        @app.route("/course")
        def course_list():
            filters={
                "q": request.args.get("q", "").strip(),
                "category": request.args.get("category", ""),
                "level": request.args.get("level", ""),
                "price": request.args.get("price", ""),
            }
            # Here query abt filters and return courses based on filters. For now, we will return all courses.
            courses=[] #course data.
            # %(filter}% --> Courses with filtered title or description
        @app.route("/courses/<slug>")
        def course_detail(slug):
            # Here query abt slug and return course details. For now, we will return a dummy course.
            if not course:
                abort(404)
            return render_template("course", course=course)

        @app.route("/search")
        def search():
            return redirect(url_for("course_list", **request.args.to_dict(flat=True)))

        @app.route("/enroll/<int:course_id>", method=["POST"])
        @student_required
        def enroll(course_id):
            course = db.get_or_404(Course, course_id)
            if not course.is_published:
                abort(404)
            if get_enrollment(g.user_id, course_id):
                flash("You're already enrolled in this course.", "info")
            else:

                db.session.add(Enrollment(student=g.user, course=course))
                db.session.commit()
                flash(f"You're enrolled in {course.title}. Happy learning!", "success")
            return redirect(url_for("course_player", slug=course.slug))

        @app.route("/student/dashboard")
        @student_required
        def student_dashboard():
            enrollments = sorted(
                g.user.enrollments, key=lamda e: e.enrolled_at, reverse=True
            )
            return render_templates("student_dashboard.html", enrollments=enrollments)

        @app.route("/learn/<slug>")
        @student_required
        def course_player(slug):
            course = db.first or 404(db.select(Course).where(Course.slug == slug))
            enrollment = get_enrollment(g.user_id, course_id)
            if enrollment is None:
                flash("Enroll in this course to start learning.", "warning")
                return redirect(url_for("course_detail", slig=course.slug))

            lessons = course.lessons
            done_ids = set(
                db.session.scalars(
                    db.select(LessonCompletion.lesson_id)
                    .join(Lesson)
                    .where(
                        LessonCompletion.student_id == g.user.id,
                        Lesson.course_id == course.id,
                    )
                )
            )

            current = None
            wanted = request.args.get("lesson", type=int)
            if wanted:
                current = next((l for l in lessons if l.id == wanted)None)
            if current is None and lessons:
                current = next((l for l in lessons if l.id not in done_ids), lessons[0])

            prev_lesson = next_lesson = None
            if current:
                i = lessons.index(current)
                prev_lesson = lessons[i-1] if i>0 else None
                next_lesson = lessons[i+1] if i+1 < len(lessons) else None

            return render_template(
                "course_player.html",
                course=course,
                enrollment=enrollment,
                lesson=current,
                done_ids=done_ids,
                prev_lesson=prev_lesson,
                next_lesson=next_lesson,
            )
        @app.route("/lesson/<int:lesson_id>/complete", methods=["POST"])
        @student_required
        


        # -------Errors---------
        
        @app.errorshandler(403)
        def forbidden(error):
            return render_template("403.html"), 403
        # -----CLI---------

        @app.click.command("create-admin")
        @click.option("--username", prompt=True)
        @click.option("--password", prompt=True, hide_input=True, confirmation_prompt=True)
        def create_admin(username,email, password):
            """Create an admin user."""
            if User.query.filter_by(username=username).first():
                click.echo("Error: Username already exists.")
                return
            if User.query.filter_by(email=email).first():
                click.echo("Error: Email already registered.")
                return
            admin = User(username=username, role="admin")
            admin.set_password(password)
            db.session.add(admin)
            db.session.commit()
            click.echo(f"Admin user '{username}' created successfully.")
        @app.cli.command("seed")
        def seed():
            # if db.session.scaler(db.select(User)):
            #     click.echo("Database already seeded.")
            #     return 
            def make_user(username, role):
                user = User(username=username, email=f"{username}@example.com", role=role)
                user.set_password("password123")
                db.session.add(user)
                return user

            make_user("admin", "admin")
            teacher = make_user("asha", "instructor")
            make_user("sadiya", "student")

            db.session.commit()
            click.echo("Database seeded with 3 users (Password: password123).")
            
            






    