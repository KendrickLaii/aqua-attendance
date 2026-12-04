/** @type {import('expo/config').ExpoConfig} */
module.exports = ({ config }) => {
  const isCpa = process.env.EXPO_PUBLIC_APP_VARIANT === 'cpa';
  const name = isCpa ? 'AQUA ERP' : 'AQUA Attendance';
  const applicationId = isCpa ? 'com.aqua.erp' : 'com.aqua.attendance';
  const icon = isCpa ? './assets/logo.png' : './assets/logo-aqua.png';
  const splashBackground = isCpa ? '#292459' : '#FFFFFF';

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
    icon,
    scheme: isCpa ? 'aqua-erp' : 'aqua-attendance',
    plugins,
    splash: {
      ...config.splash,
      image: icon,
      backgroundColor: splashBackground,
    },
    ios: {
      ...config.ios,
      bundleIdentifier: applicationId,
    },
    android: {
      ...config.android,
      package: applicationId,
      adaptiveIcon: {
        ...(config.android?.adaptiveIcon ?? {}),
        foregroundImage: icon,
        backgroundColor: splashBackground,
      },
    },
  };
};
