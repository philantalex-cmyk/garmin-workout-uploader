"""
Garmin Workout Uploader — Application web (version hébergée)
Programme : Courir un 5km en moins de 25 minutes

Déploiement : Render.com (gratuit)
"""

import datetime
import json
import os
from flask import Flask, render_template, request, Response, stream_with_context

try:
    from garminconnect import Garmin
except ImportError:
    print("ERREUR : pip install flask garminconnect gunicorn")
    exit(1)

app = Flask(__name__)


# ─────────────────────────────────────────────────────────
# CONSTRUCTEURS DE SÉANCES
# ─────────────────────────────────────────────────────────

def make_step(order, type_id, type_key, secs):
    return {
        "type": "ExecutableStepDTO",
        "stepOrder": order,
        "stepType": {"stepTypeId": type_id, "stepTypeKey": type_key},
        "endCondition": {"conditionTypeId": 2, "conditionTypeKey": "time"},
        "endConditionValue": secs,
        "targetType": {"workoutTargetTypeId": 1, "workoutTargetTypeKey": "no.target"},
    }

def make_repeat(order, reps, eff_id, eff_key, eff_secs, rec_id, rec_key, rec_secs):
    return {
        "type": "RepeatGroupDTO",
        "stepOrder": order,
        "stepType": {"stepTypeId": 6, "stepTypeKey": "repeat"},
        "endCondition": {"conditionTypeId": 7, "conditionTypeKey": "iterations"},
        "endConditionValue": reps,
        "numberOfIterations": reps,
        "workoutSteps": [
            make_step(1, eff_id, eff_key, eff_secs),
            make_step(2, rec_id, rec_key, rec_secs),
        ]
    }

def ec(name, mins):
    return {
        "workoutName": name,
        "sportType": {"sportTypeId": 1, "sportTypeKey": "running"},
        "workoutSegments": [{"segmentOrder": 1,
            "sportType": {"sportTypeId": 1, "sportTypeKey": "running"},
            "workoutSteps": [make_step(1, 3, "interval", mins * 60)]}]
    }

def epi(name, reps, effort_secs, recovery_secs):
    return {
        "workoutName": name,
        "sportType": {"sportTypeId": 1, "sportTypeKey": "running"},
        "workoutSegments": [{"segmentOrder": 1,
            "sportType": {"sportTypeId": 1, "sportTypeKey": "running"},
            "workoutSteps": [
                make_step(1, 1, "warmup", 600),
                make_repeat(2, reps, 3, "interval", effort_secs, 4, "recovery", recovery_secs),
                make_step(3, 2, "cooldown", 300),
            ]}]
    }

def run_walk(name, reps, run_secs, walk_secs):
    return {
        "workoutName": name,
        "sportType": {"sportTypeId": 1, "sportTypeKey": "running"},
        "workoutSegments": [{"segmentOrder": 1,
            "sportType": {"sportTypeId": 1, "sportTypeKey": "running"},
            "workoutSteps": [
                make_repeat(1, reps, 3, "interval", run_secs, 4, "recovery", walk_secs),
            ]}]
    }


# ─────────────────────────────────────────────────────────
# GÉNÉRATION DU PROGRAMME COMPLET
# ─────────────────────────────────────────────────────────

def generate_workouts(start_date, include_first=False):
    def d(week, day):
        return (start_date + datetime.timedelta(weeks=(week - 3), days=day)).isoformat()

    workouts = []
    if include_first:
        workouts.append((d(3, 0), epi("Sem.3 Mar – EPI 15s/15s (Diff.6)", 30, 15, 15)))

    workouts += [
        (d(3, 1), ec ("Sem.3 Mer – Course 10min (Diff.2-4)",  10)),
        (d(3, 3), ec ("Sem.3 Ven – Course 15min (Diff.2-4)",  15)),
        (d(3, 4), ec ("Sem.3 Sam – Course 10min (Diff.2)",    10)),
        (d(3, 5), ec ("Sem.3 Dim – Course 20min (Diff.6-7)",  20)),

        (d(4, 0), epi("Sem.4 Mar – EPI 15s/15s (Diff.6)",     40,  15,  15)),
        (d(4, 1), ec ("Sem.4 Mer – Course 10min (Diff.2-4)",  10)),
        (d(4, 2), epi("Sem.4 Jeu – EPI 1min/1min (Diff.6)",   12,  60,  60)),
        (d(4, 3), ec ("Sem.4 Ven – Course 10min (Diff.2-4)",  10)),
        (d(4, 4), ec ("Sem.4 Sam – Course 10min (Diff.3)",    10)),
        (d(4, 5), ec ("Sem.4 Dim – Course 25min (Diff.6-7)",  25)),

        (d(5, 0), epi("Sem.5 Mar – EPI 15s/15s (Diff.6)",     60,  15,  15)),
        (d(5, 1), ec ("Sem.5 Mer – Course 15min (Diff.2-4)",  15)),
        (d(5, 2), epi("Sem.5 Jeu – EPI 1min/1min (Diff.6)",   12,  60,  60)),
        (d(5, 3), ec ("Sem.5 Ven – Course 10min (Diff.2-4)",  10)),
        (d(5, 4), ec ("Sem.5 Sam – Course 10min (Diff.3)",    10)),
        (d(5, 5), ec ("Sem.5 Dim – Course 30min (Diff.6-7)",  30)),

        (d(6, 0), epi("Sem.6 Mar – EPI 15s/15s (Diff.6)",     60,  15,  15)),
        (d(6, 1), ec ("Sem.6 Mer – Course 15min (Diff.2-4)",  15)),
        (d(6, 2), epi("Sem.6 Jeu – EPI 3min/1min (Diff.7)",    7, 180,  60)),
        (d(6, 3), ec ("Sem.6 Ven – Course 15min (Diff.2-4)",  15)),
        (d(6, 4), ec ("Sem.6 Sam – Course 15min (Diff.3)",    15)),
        (d(6, 5), ec ("Sem.6 Dim – Course 30min (Diff.7)",    30)),

        (d(7, 0), epi("Sem.7 Mar – EPI 1min/1min (Diff.6)",   17,  60,  60)),
        (d(7, 1), ec ("Sem.7 Mer – Course 20min (Diff.2-4)",  20)),
        (d(7, 2), epi("Sem.7 Jeu – EPI 3min/1min (Diff.7)",    8, 180,  60)),
        (d(7, 3), ec ("Sem.7 Ven – Course 10min (Diff.3)",    10)),
        (d(7, 4), ec ("Sem.7 Sam – Course 15min (Diff.3)",    15)),
        (d(7, 5), ec ("Sem.7 Dim – Course 35min (Diff.8)",    35)),

        (d(8, 0), epi("Sem.8 Mar – EPI 1min/1min (Diff.6)",   17,  60,  60)),
        (d(8, 1), ec ("Sem.8 Mer – Course 20min (Diff.2-4)",  20)),
        (d(8, 2), epi("Sem.8 Jeu – EPI 3min/1min (Diff.6)",    8, 180,  60)),
        (d(8, 3), ec ("Sem.8 Ven – Course 10min (Diff.3)",    10)),
        (d(8, 4), ec ("Sem.8 Sam – Course 15min (Diff.3)",    15)),
        (d(8, 5), ec ("Sem.8 Dim – Course 25min (Diff.5)",    25)),

        (d(9, 0), epi("Sem.9 Mar – EPI 1min/1min (Diff.8)",   20,  60,  60)),
        (d(9, 1), ec ("Sem.9 Mer – Course 25min (Diff.2-4)",  25)),
        (d(9, 2), epi("Sem.9 Jeu – EPI 5min/1min (Diff.8)",    6, 300,  60)),
        (d(9, 3), ec ("Sem.9 Ven – Course 10min (Diff.3)",    10)),
        (d(9, 4), ec ("Sem.9 Sam – Course 20min (Diff.3)",    20)),
        (d(9, 5), ec ("Sem.9 Dim – Course 40min (Diff.9)",    40)),

        (d(10, 0), epi("Sem.10 Mar – EPI 3min/1min (Diff.8)", 10, 180,  60)),
        (d(10, 1), ec ("Sem.10 Mer – Course 25min (Diff.2-4)",25)),
        (d(10, 2), epi("Sem.10 Jeu – EPI 5min/1min (Diff.8)",  6, 300,  60)),
        (d(10, 3), ec ("Sem.10 Ven – Course 10min (Diff.3)",  10)),
        (d(10, 4), ec ("Sem.10 Sam – Course 20min (Diff.3)",  20)),
        (d(10, 5), ec ("Sem.10 Dim – Course 40min (Diff.9)",  40)),

        (d(11, 0), epi("Sem.11 Mar – EPI 15s/15s (Diff.6)",   60,  15,  15)),
        (d(11, 1), ec ("Sem.11 Mer – Course 15min (Diff.2-4)",15)),
        (d(11, 2), epi("Sem.11 Jeu – EPI 1min/1min (Diff.6)", 15,  60,  60)),
        (d(11, 4), epi("Sem.11 Sam – EPI 15s/15s (Diff.3)",   40,  15,  15)),
        (d(11, 5), ec ("Sem.11 Dim – Course 30min (Diff.8)",  30)),

        (d(12, 0), epi("Sem.12 Mar – EPI 1min/1min (Diff.6)", 15,  60,  60)),
        (d(12, 1), ec ("Sem.12 Mer – Course 15min (Diff.2-4)",15)),
        (d(12, 3), epi("Sem.12 Ven – EPI 15s/15s (Diff.3)",   50,  15,  15)),

        (d(13, 2), ec      ("Sem.13 Jeu – Cross-training 10min (Diff.2)",       10)),
        (d(13, 3), ec      ("Sem.13 Ven – Cross-training 20min (Diff.3)",       20)),
        (d(13, 4), run_walk("Sem.13 Sam – 5x (1min course / 1min marche)",  5,  60, 60)),
        (d(13, 5), run_walk("Sem.13 Dim – 7x (1min course / 1min marche)",  7,  60, 60)),

        (d(14, 0), run_walk("Sem.14 Mar – 10x (1min course / 1min marche)", 10,  60,  60)),
        (d(14, 1), run_walk("Sem.14 Mer – 7x (2min course / 1min marche)",   7, 120,  60)),
        (d(14, 3), run_walk("Sem.14 Ven – 10x (2min course / 1min marche)", 10, 120,  60)),
        (d(14, 4), run_walk("Sem.14 Sam – 7x (3min course / 1min marche)",   7, 180,  60)),
        (d(14, 5), run_walk("Sem.14 Dim – 10x (3min course / 1min marche)", 10, 180,  60)),
    ]
    return workouts


# ─────────────────────────────────────────────────────────
# ROUTES
# ─────────────────────────────────────────────────────────

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/upload", methods=["POST"])
def upload():
    email          = request.form.get("email", "").strip()
    password       = request.form.get("password", "")
    start_date_str = request.form.get("start_date", "")
    include_first  = request.form.get("include_first") == "on"

    def sse(data):
        return f"data: {json.dumps(data, ensure_ascii=False)}\n\n"

    def generate():
        yield sse({"type": "status", "message": "Connexion à Garmin Connect..."})
        try:
            client = Garmin(email, password)
            client.login()
            yield sse({"type": "connected", "message": f"Connecté : {email}"})
        except Exception as e:
            yield sse({"type": "error", "message": f"Connexion impossible : {e}"})
            return

        try:
            start_date = datetime.date.fromisoformat(start_date_str)
        except ValueError:
            yield sse({"type": "error", "message": "Date invalide."})
            return

        workouts = generate_workouts(start_date, include_first)
        total = len(workouts)
        yield sse({"type": "total", "total": total})

        success_count = 0
        error_count   = 0

        for i, (date_str, workout_def) in enumerate(workouts):
            name = workout_def["workoutName"]
            yield sse({"type": "uploading", "current": i + 1, "total": total,
                       "name": name, "date": date_str})
            try:
                resp = client.garth.post(
                    "connectapi", "/workout-service/workout", json=workout_def
                )
                workout_id = resp.json().get("workoutId")
                client.garth.post(
                    "connectapi",
                    f"/workout-service/schedule/{workout_id}",
                    json={"date": date_str}
                )
                yield sse({"type": "ok", "name": name, "date": date_str})
                success_count += 1
            except Exception as e:
                detail = ""
                try:
                    detail = e.error.response.text
                except Exception:
                    pass
                yield sse({"type": "fail", "name": name, "date": date_str,
                           "error": str(e), "detail": detail})
                error_count += 1

        yield sse({"type": "done", "success": success_count, "errors": error_count})

    return Response(stream_with_context(generate()), mimetype="text/event-stream")


# ─────────────────────────────────────────────────────────
# DÉMARRAGE
# ─────────────────────────────────────────────────────────

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    print(f"\n🏃 Garmin Workout Uploader → http://localhost:{port}\n")
    app.run(host="0.0.0.0", port=port, debug=False, threaded=True)
