import { Navigate, Route, Routes, useLocation, useParams } from "react-router-dom";
import { Spinner } from "./components/ui";
import { homePath, useMe } from "./lib/me";
import DemoController from "./pages/DemoController";
import Login from "./pages/Login";
import VoiceLab from "./pages/VoiceLab";
import ParentHome from "./pages/parent/ParentHome";
import PortalHome from "./pages/portal/PortalHome";
import { PortalAttendance, PortalGrades, PortalHomework, PortalNotes, PortalNotices, PortalPractice, PortalTimetable } from "./pages/portal/PortalPages";
import CircularPage from "./pages/principal/Circular";
import PrincipalHome from "./pages/principal/PrincipalHome";
import Ask from "./pages/student/Ask";
import ExplainBack from "./pages/student/ExplainBack";
import LiveDoubt from "./pages/student/LiveDoubt";
import NotePage from "./pages/student/NotePage";
import TakeQuiz from "./pages/student/TakeQuiz";
import TeachAmma from "./pages/student/TeachAmma";
import Dashboard from "./pages/teacher/Dashboard";
import LectureReview from "./pages/teacher/LectureReview";
import LiveClass from "./pages/teacher/LiveClass";
import { Gradebook, NotesLibrary, TeacherHomework, TeacherStudents } from "./pages/teacher/LmsPages";
import QuizMaker from "./pages/teacher/QuizMaker";
import TeacherHome from "./pages/teacher/TeacherHome";

function RequireRole({ roles, children }: { roles: string[]; children: React.ReactNode }) {
  const { me, loading } = useMe();
  const loc = useLocation();
  if (loading) return <div className="grid min-h-dvh place-items-center"><Spinner /></div>;
  if (!me) return <Navigate to="/" replace state={{ from: loc.pathname }} />;
  if (!roles.includes(me.role)) return <Navigate to={homePath(me.role)} replace />;
  return <>{children}</>;
}

const T = (el: React.ReactNode) => <RequireRole roles={["teacher"]}>{el}</RequireRole>;
const P = (el: React.ReactNode) => <RequireRole roles={["student", "parent"]}>{el}</RequireRole>;
const S = (el: React.ReactNode) => <RequireRole roles={["student"]}>{el}</RequireRole>;

function Legacy({ to }: { to: string }) {
  const params = useParams();
  return <Navigate to={to.replace(/:(\w+)/g, (_, k) => params[k] ?? "")} replace />;
}

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Login />} />
      <Route path="/demo" element={<DemoController />} />
      <Route path="/dev/voice" element={<VoiceLab />} />

      <Route path="/teacher" element={T(<TeacherHome />)} />
      <Route path="/teacher/live/:id" element={T(<LiveClass />)} />
      <Route path="/teacher/lecture/:id" element={T(<LectureReview />)} />
      <Route path="/teacher/notes" element={T(<NotesLibrary />)} />
      <Route path="/teacher/homework" element={T(<TeacherHomework />)} />
      <Route path="/teacher/grades" element={T(<Gradebook />)} />
      <Route path="/teacher/students" element={T(<TeacherStudents />)} />
      <Route path="/teacher/quiz" element={T(<QuizMaker />)} />
      <Route path="/teacher/dashboard" element={T(<Dashboard />)} />

      <Route path="/portal" element={P(<PortalHome />)} />
      <Route path="/portal/notes" element={P(<PortalNotes />)} />
      <Route path="/portal/notes/:noteId" element={P(<NotePage />)} />
      <Route path="/portal/homework" element={P(<PortalHomework />)} />
      <Route path="/portal/grades" element={P(<PortalGrades />)} />
      <Route path="/portal/attendance" element={P(<PortalAttendance />)} />
      <Route path="/portal/timetable" element={P(<PortalTimetable />)} />
      <Route path="/portal/notices" element={P(<PortalNotices />)} />
      <Route path="/portal/messages" element={<RequireRole roles={["parent"]}><ParentHome /></RequireRole>} />
      <Route path="/portal/practice" element={S(<PortalPractice />)} />
      <Route path="/portal/explain" element={S(<ExplainBack />)} />
      <Route path="/portal/teach-amma" element={S(<TeachAmma />)} />
      <Route path="/portal/ask" element={S(<Ask />)} />
      <Route path="/portal/quiz/:id" element={S(<TakeQuiz />)} />
      <Route path="/portal/live/:id" element={S(<LiveDoubt />)} />

      <Route path="/principal" element={<RequireRole roles={["principal"]}><PrincipalHome /></RequireRole>} />
      <Route path="/principal/circular" element={<RequireRole roles={["principal"]}><CircularPage /></RequireRole>} />

      {/* old URLs */}
      <Route path="/student" element={<Navigate to="/portal" replace />} />
      <Route path="/student/notes" element={<Navigate to="/portal/notes" replace />} />
      <Route path="/student/notes/:noteId" element={<Legacy to="/portal/notes/:noteId" />} />
      <Route path="/student/live/:id" element={<Legacy to="/portal/live/:id" />} />
      <Route path="/student/quiz/:id" element={<Legacy to="/portal/quiz/:id" />} />
      <Route path="/student/explain" element={<Navigate to="/portal/explain" replace />} />
      <Route path="/student/teach-amma" element={<Navigate to="/portal/teach-amma" replace />} />
      <Route path="/student/ask" element={<Navigate to="/portal/ask" replace />} />
      <Route path="/parent" element={<Navigate to="/portal/messages" replace />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
