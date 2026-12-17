(function (root, factory) {
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.ShikshaSetuMockApi = api;
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';

  const STUDENTS = [
    { student_id: 'S-1001', name: 'Aarav Patil', center: 'Gadchiroli', state: 'Maharashtra', attendance_rate: 91, test_score: 68, dropout_risk: 'LOW' },
    { student_id: 'S-1002', name: 'Meera Kothur', center: 'Kothur', state: 'Telangana', attendance_rate: 88, test_score: 72, dropout_risk: 'HIGH' },
    { student_id: 'S-1003', name: 'Rohan Das', center: 'Kalahandi', state: 'Odisha', attendance_rate: 74, test_score: 55, dropout_risk: 'HIGH' },
    { student_id: 'S-1004', name: 'Ananya Rao', center: 'Warangal', state: 'Telangana', attendance_rate: 96, test_score: 84, dropout_risk: 'LOW' },
    { student_id: 'S-1005', name: 'Imran Shaikh', center: 'Nanded', state: 'Maharashtra', attendance_rate: 82, test_score: 63, dropout_risk: 'MEDIUM' },
    { student_id: 'S-1006', name: 'Sunita Majhi', center: 'Koraput', state: 'Odisha', attendance_rate: 69, test_score: null, dropout_risk: 'HIGH' },
  ];

  const MOCK_STUDENTS = Object.freeze(
    STUDENTS.map((student) => Object.freeze({ ...student }))
  );

  function cloneStudent(student) {
    return { ...student };
  }

  function listStudents(options) {
    const settings = options && typeof options === 'object' ? options : {};
    const requestedDelay = Number(settings.delay);
    const delay = Number.isFinite(requestedDelay) && requestedDelay > 0 ? requestedDelay : 0;
    const fail = Boolean(settings.fail);

    return new Promise((resolve, reject) => {
      const respond = () => {
        if (fail) {
          reject(new Error('Mock student API is unavailable'));
          return;
        }
        const records = STUDENTS.map(cloneStudent);
        resolve({
          records,
          meta: {
            source: 'mock',
            count: records.length,
            generated_at: new Date().toISOString(),
          },
        });
      };

      if (delay > 0) setTimeout(respond, delay);
      else Promise.resolve().then(respond);
    });
  }

  return {
    listStudents,
    MOCK_STUDENTS,
  };
});
