/** @type {import('expo/config').ExpoConfig} */
module.exports = ({ config }) => {
  const isCpa = process.env.EXPO_PUBLIC_APP_VARIANT === 'cpa';
  const name = isCpa ? 'AQUA ERP' : 'AQUA Attendance';
  const applicationId = isCpa ? 'com.aqua.erp' : 'com.aqua.attendance';

  const plugins = (config.plugins || []).map((plugin) => {
    if (Array.isArray(plugin) && plugin[0] === 'expo-camera') {
      return [
        plugin[0],
        {
          ...plugin[1],
          cameraPermission: `Allow ${name} to use the camera for QR code scanning.`,
        },
      ];
    }
    return plugin;
  });

  return {
    ...config,
    name,
    scheme: isCpa ? 'aqua-erp' : 'aqua-attendance',
    plugins,
    ios: {
      ...config.ios,
      bundleIdentifier: applicationId,
    },
    android: {
      ...config.android,
      package: applicationId,
    },
  };
};
