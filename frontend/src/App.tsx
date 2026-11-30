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
import NotePage from "./pages/student/NotePage";
import TakeQuiz from "./pages/student/TakeQuiz";
import TeachAmma from "./pages/student/TeachAmma";
import Dashboard from "./pages/teacher/Dashboard";
import LectureReview from "./pages/teacher/LectureReview";
import LiveClass from "./pages/teacher/LiveClass";
import { Gradebook, NotesLibrary, TeacherHomework, TeacherStudents } from "./pages/teacher/LmsPages";
import QuizMaker from "./pages/teacher/QuizMaker";
import TeacherHome from "./pages/teacher/TeacherHome";

function RequireRole({ roles, children, admin }: { roles: string[]; children: React.ReactNode; admin?: boolean }) {
  const { me, loading } = useMe();
  const loc = useLocation();
  if (loading) return <div className="grid min-h-dvh place-items-center"><Spinner /></div>;
  if (!me) return <Navigate to="/" replace state={{ from: loc.pathname }} />;
  if (!roles.includes(me.role) || (admin && me.role !== "principal" && !me.is_admin)) return <Navigate to={homePath(me.role)} replace />;
  return <>{children}</>;
}

// Three roles: teacher, principal (= teacher with admin rights), family (parent + child on one phone).
const T = (el: React.ReactNode) => <RequireRole roles={["teacher", "principal"]}>{el}</RequireRole>;
const P = (el: React.ReactNode) => <RequireRole roles={["student", "parent"]}>{el}</RequireRole>;
const A = (el: React.ReactNode) => <RequireRole roles={["principal", "teacher"]} admin>{el}</RequireRole>;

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
      <Route path="/portal/messages" element={P(<ParentHome />)} />
      <Route path="/portal/practice" element={P(<PortalPractice />)} />
      <Route path="/portal/explain" element={P(<ExplainBack />)} />
      <Route path="/portal/teach-amma" element={P(<TeachAmma />)} />
      <Route path="/portal/ask" element={P(<Ask />)} />
      <Route path="/portal/quiz/:id" element={P(<TakeQuiz />)} />
      {/* live in-class doubts removed: doubts are asked at home on the notes ("I didn't get this") */}
      <Route path="/portal/live/:id" element={<Navigate to="/portal" replace />} />

      <Route path="/principal" element={A(<PrincipalHome />)} />
      <Route path="/principal/circular" element={A(<CircularPage />)} />

      {/* old URLs */}
      <Route path="/student" element={<Navigate to="/portal" replace />} />
      <Route path="/student/notes" element={<Navigate to="/portal/notes" replace />} />
      <Route path="/student/notes/:noteId" element={<Legacy to="/portal/notes/:noteId" />} />
      <Route path="/student/quiz/:id" element={<Legacy to="/portal/quiz/:id" />} />
      <Route path="/student/explain" element={<Navigate to="/portal/explain" replace />} />
      <Route path="/student/teach-amma" element={<Navigate to="/portal/teach-amma" replace />} />
      <Route path="/student/ask" element={<Navigate to="/portal/ask" replace />} />
      <Route path="/parent" element={<Navigate to="/portal/messages" replace />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
